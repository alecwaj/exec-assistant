import asyncio
import json
import time
import uuid
from pathlib import Path

import structlog
from langchain_anthropic import ChatAnthropic

from exec_assistant.agents.gap import run_gap
from exec_assistant.agents.prioritizer import run_prioritizer
from exec_assistant.agents.sequencer import run_sequencer
from exec_assistant.config import Settings
from exec_assistant.models import (
    PipelineOutput,
    RunContext,
    SourceBundle,
    WriteBackAction,
)
from exec_assistant.sources.calendar import CalendarSource
from exec_assistant.sources.goals import GoalsSource
from exec_assistant.sources.history import HistorySource
from exec_assistant.sources.obsidian import ObsidianSource
from exec_assistant.writeback import calendar as wb_calendar
from exec_assistant.writeback import email as wb_email
from exec_assistant.writeback import obsidian as wb_obsidian

logger = structlog.get_logger(__name__)


async def run_pipeline(
    prompt: str,
    time_window: str,
    settings: Settings,
    obsidian_folder: str | None = None,
    obsidian_tag: str | None = None,
) -> PipelineOutput:
    run_id = str(uuid.uuid4())[:8]
    started_at = time.monotonic()

    context = RunContext(
        prompt=prompt,
        time_window=time_window,
        obsidian_folder_filter=obsidian_folder,
        obsidian_tag_filter=obsidian_tag,
    )

    # Load all sources in parallel
    calendar_source = CalendarSource(settings.google_credentials_path, settings.google_token_path)
    obsidian_source = ObsidianSource(settings.obsidian_vault_path)
    goals_source = GoalsSource(settings.goals_file)
    history_source = HistorySource(settings.history_dir)

    calendar_events, obsidian_notes, goals, history = await asyncio.gather(
        calendar_source.load(context),
        obsidian_source.load(context),
        goals_source.load(context),
        history_source.load(context),
    )

    sources = SourceBundle(
        calendar_events=calendar_events,
        obsidian_notes=obsidian_notes,
        goals=goals,
        history_summary=history,
    )

    llm = ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
    )

    # Chain 1: Prioritizer
    prioritizer_output = await run_prioritizer(
        context=context,
        calendar_events=calendar_events,
        obsidian_notes=obsidian_notes,
        goals=goals,
        history=history,
        llm=llm,
    )

    # Chain 2: Gap Detector
    gap_output = await run_gap(
        context=context,
        prioritizer_output=prioritizer_output,
        obsidian_notes=obsidian_notes,
        goals=goals,
        llm=llm,
    )

    # Chain 3: Sequencer
    sequencer_output = await run_sequencer(
        context=context,
        prioritizer_output=prioritizer_output,
        gap_output=gap_output,
        calendar_events=calendar_events,
        llm=llm,
    )

    run_duration = time.monotonic() - started_at

    output = PipelineOutput(
        context=context,
        sources=sources,
        prioritizer=prioritizer_output,
        gaps=gap_output,
        sequence=sequencer_output,
        model=settings.anthropic_model,
        cost_usd=0.0,  # token cost tracking can be added via LangChain callbacks
        run_duration_seconds=round(run_duration, 2),
        run_id=run_id,
    )

    # Persist report
    _save_report(output, settings.history_dir)

    # Execute write-back actions
    if not settings.dry_run and sequencer_output.write_back_actions:
        await _execute_write_back(sequencer_output.write_back_actions, settings)

    logger.info("pipeline_complete", run_id=run_id, duration=output.run_duration_seconds)
    return output


def _save_report(output: PipelineOutput, history_dir: Path) -> None:
    history_dir.mkdir(parents=True, exist_ok=True)
    date_str = output.context.requested_at.strftime("%Y-%m-%d")
    report_path = history_dir / f"{date_str}-{output.run_id}.json"
    report_path.write_text(output.model_dump_json(indent=2), encoding="utf-8")
    # Update latest.json
    (history_dir / "latest.json").write_text(output.model_dump_json(indent=2), encoding="utf-8")
    logger.info("report_saved", path=str(report_path))


async def _execute_write_back(
    actions: list[WriteBackAction], settings: Settings
) -> None:
    for action in actions:
        try:
            if action.action_type == "create_calendar_event":
                wb_calendar.create_event(
                    action,
                    settings.google_credentials_path,
                    settings.google_token_path,
                    dry_run=settings.dry_run,
                )
            elif action.action_type == "append_obsidian_note":
                wb_obsidian.append_to_note(action, settings.obsidian_vault_path, dry_run=settings.dry_run)
            elif action.action_type == "create_obsidian_note":
                wb_obsidian.create_note(action, settings.obsidian_vault_path, dry_run=settings.dry_run)
            elif action.action_type == "send_email":
                wb_email.send_email(
                    action,
                    settings.email_address,
                    settings.email_app_password,
                    settings.email_smtp_host,
                    settings.email_smtp_port,
                    dry_run=settings.dry_run,
                )
            elif action.action_type == "draft_email":
                draft = wb_email.draft_email(action)
                logger.info("email_draft_ready", draft=draft)
        except Exception as exc:
            logger.error("writeback_failed", action_type=action.action_type, error=str(exc))
