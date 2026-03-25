import asyncio

import structlog
from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from exec_assistant.config import Settings
from exec_assistant.models import PipelineOutput
from exec_assistant.pipeline import run_pipeline

logger = structlog.get_logger(__name__)

_DEFAULT_TIME_WINDOW = "today"


def _format_output(output: PipelineOutput) -> str:
    """Format pipeline output as a Telegram message."""
    lines: list[str] = []

    # Summary (lead with this)
    lines.append(output.sequence.summary)
    lines.append("")

    # Time blocks
    lines.append("*Your sequence:*")
    for block in output.sequence.time_blocks:
        lines.append(
            f"  +{block.start_offset_minutes}m · {block.duration_minutes}min · {block.task}"
        )

    # Gaps (if any)
    if output.gaps.gaps:
        lines.append("")
        lines.append("*Don't forget:*")
        for gap in output.gaps.gaps:
            lines.append(f"  · {gap.title} → {gap.suggested_action}")

    # Write-back confirmations
    if output.sequence.write_back_actions:
        lines.append("")
        lines.append("*Actions taken:*")
        for action in output.sequence.write_back_actions:
            lines.append(f"  ✓ {action.action_type.replace('_', ' ')} — {action.triggered_by}")

    lines.append(f"\n_({output.run_duration_seconds}s · {output.model})_")
    return "\n".join(lines)


async def _handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    message_text = update.message.text if update.message and update.message.text else ""

    if not message_text.strip():
        return

    await update.message.reply_text("Running…")

    # Parse optional time window prefix: "next 2 hours: <rest of prompt>"
    time_window = settings.default_time_window
    prompt = message_text

    if ":" in message_text:
        candidate_window, _, rest = message_text.partition(":")
        candidate_window = candidate_window.strip()
        # Heuristic: if the part before ":" looks like a time expression, use it
        time_keywords = ("next", "today", "tomorrow", "hour", "minute", "day", "week")
        if any(kw in candidate_window.lower() for kw in time_keywords):
            time_window = candidate_window
            prompt = rest.strip()

    try:
        output = await run_pipeline(
            prompt=prompt,
            time_window=time_window,
            settings=settings,
        )
        reply = _format_output(output)
        await update.message.reply_text(reply, parse_mode="Markdown")
    except Exception as exc:
        logger.error("telegram_pipeline_error", error=str(exc))
        await update.message.reply_text(f"Error: {exc}")


def start_bot(settings: Settings) -> None:
    """Start the Telegram bot (blocking)."""
    application = Application.builder().token(settings.telegram_bot_token).build()
    application.bot_data["settings"] = settings

    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, _handle_message)
    )

    logger.info("telegram_bot_starting")
    application.run_polling(allowed_updates=Update.ALL_TYPES)
