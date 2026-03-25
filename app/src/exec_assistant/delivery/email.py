import asyncio
import email as email_lib
import imaplib
import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import structlog

from exec_assistant.config import Settings
from exec_assistant.models import PipelineOutput
from exec_assistant.pipeline import run_pipeline

logger = structlog.get_logger(__name__)

_POLL_INTERVAL_SECONDS = 30
_SUBJECT_PREFIX = "[exec-assistant]"


def _format_output_as_email(output: PipelineOutput) -> str:
    lines = [output.sequence.summary, ""]

    lines.append("YOUR SEQUENCE")
    lines.append("-" * 40)
    for block in output.sequence.time_blocks:
        lines.append(
            f"+{block.start_offset_minutes}m  |  {block.duration_minutes} min  |  {block.task}"
        )
        lines.append(f"   {block.rationale}")
        lines.append("")

    if output.gaps.gaps:
        lines.append("DON'T FORGET")
        lines.append("-" * 40)
        for gap in output.gaps.gaps:
            lines.append(f"• {gap.title}")
            lines.append(f"  → {gap.suggested_action}")
            lines.append("")

    if output.sequence.write_back_actions:
        lines.append("ACTIONS TAKEN")
        lines.append("-" * 40)
        for action in output.sequence.write_back_actions:
            lines.append(f"✓ {action.action_type.replace('_', ' ')}: triggered by '{action.triggered_by}'")
        lines.append("")

    lines.append(f"Run: {output.run_id}  |  {output.run_duration_seconds}s  |  {output.model}")
    return "\n".join(lines)


def send_report(output: PipelineOutput, settings: Settings) -> None:
    """Send a pipeline output as an email to the user."""
    body = _format_output_as_email(output)
    subject = f"{_SUBJECT_PREFIX} {output.sequence.summary[:60]}"

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = settings.email_address
    message["To"] = settings.email_address
    message["X-Run-ID"] = output.run_id
    message.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(settings.email_smtp_host, settings.email_smtp_port) as server:
        server.starttls()
        server.login(settings.email_address, settings.email_app_password)
        server.sendmail(settings.email_address, settings.email_address, message.as_string())

    logger.info("email_report_sent", run_id=output.run_id)


def _get_unseen_replies(settings: Settings) -> list[tuple[str, str]]:
    """Poll IMAP for unseen replies to exec-assistant emails. Returns (subject, body) pairs."""
    replies: list[tuple[str, str]] = []

    with imaplib.IMAP4_SSL(settings.email_imap_host, settings.email_imap_port) as mail:
        mail.login(settings.email_address, settings.email_app_password)
        mail.select("inbox")

        _, message_ids = mail.search(None, f'UNSEEN SUBJECT "{_SUBJECT_PREFIX}"')
        for message_id in message_ids[0].split():
            _, msg_data = mail.fetch(message_id, "(RFC822)")
            raw = msg_data[0][1]
            msg = email_lib.message_from_bytes(raw)
            subject = msg.get("Subject", "")
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode("utf-8", errors="replace")
                        break
            else:
                body = msg.get_payload(decode=True).decode("utf-8", errors="replace")
            replies.append((subject, body.strip()))
            mail.store(message_id, "+FLAGS", "\\Seen")

    return replies


def start_email_listener(settings: Settings) -> None:
    """Poll IMAP for replies and run the pipeline with the reply as the prompt (blocking)."""
    logger.info("email_listener_starting", poll_interval=_POLL_INTERVAL_SECONDS)

    while True:
        try:
            replies = _get_unseen_replies(settings)
            for subject, body in replies:
                logger.info("email_reply_received", subject=subject)
                output = asyncio.run(
                    run_pipeline(
                        prompt=body,
                        time_window=settings.default_time_window,
                        settings=settings,
                    )
                )
                send_report(output, settings)
        except Exception as exc:
            logger.error("email_listener_error", error=str(exc))

        time.sleep(_POLL_INTERVAL_SECONDS)
