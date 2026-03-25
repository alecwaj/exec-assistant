import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import structlog

from exec_assistant.models import WriteBackAction

logger = structlog.get_logger(__name__)


def send_email(
    action: WriteBackAction,
    from_address: str,
    app_password: str,
    smtp_host: str,
    smtp_port: int,
    dry_run: bool = False,
) -> str:
    """Send an email via Gmail SMTP. Returns a status string."""
    if not action.email_to or not action.email_subject or not action.email_body:
        raise ValueError("send_email requires email_to, email_subject, email_body")

    if dry_run:
        logger.info(
            "dry_run_email_send",
            to=action.email_to,
            subject=action.email_subject,
            body_preview=action.email_body[:100],
        )
        return f"[dry run] would send to {action.email_to}: {action.email_subject}"

    message = MIMEMultipart("alternative")
    message["Subject"] = action.email_subject
    message["From"] = from_address
    message["To"] = action.email_to
    message.attach(MIMEText(action.email_body, "plain"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(from_address, app_password)
        server.sendmail(from_address, action.email_to, message.as_string())

    logger.info("email_sent", to=action.email_to, subject=action.email_subject)
    return f"Sent to {action.email_to}"


def draft_email(action: WriteBackAction) -> str:
    """Return the email draft as a formatted string (no sending)."""
    if not action.email_to or not action.email_subject or not action.email_body:
        raise ValueError("draft_email requires email_to, email_subject, email_body")

    draft = (
        f"To: {action.email_to}\n"
        f"Subject: {action.email_subject}\n"
        f"---\n"
        f"{action.email_body}"
    )
    logger.info("email_drafted", to=action.email_to, subject=action.email_subject)
    return draft
