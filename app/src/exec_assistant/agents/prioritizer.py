import json
from pathlib import Path

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from exec_assistant.models import (
    CalendarEvent,
    ObsidianNote,
    PrioritizerOutput,
    RunContext,
)

logger = structlog.get_logger(__name__)

_PROMPT_PATH = Path(__file__).parent / "prompts" / "prioritizer.md"


def _format_calendar_events(events: list[CalendarEvent]) -> str:
    if not events:
        return "No calendar events in this window."
    lines = []
    for event in events:
        lines.append(
            f"- [{event.start.strftime('%H:%M')}–{event.end.strftime('%H:%M')}] {event.title}"
            + (f" — {event.description[:200]}" if event.description else "")
        )
    return "\n".join(lines)


def _format_notes(notes: list[ObsidianNote]) -> str:
    if not notes:
        return "No Obsidian notes loaded."
    lines = []
    for note in notes[:30]:  # cap for context window
        tags = f" [{', '.join(note.tags)}]" if note.tags else ""
        lines.append(f"### {note.title}{tags}\n{note.content[:500]}\n")
    return "\n".join(lines)


async def run_prioritizer(
    context: RunContext,
    calendar_events: list[CalendarEvent],
    obsidian_notes: list[ObsidianNote],
    goals: str,
    history: str,
    llm: ChatAnthropic,
) -> PrioritizerOutput:
    system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")

    human_content = f"""## Time window
{context.time_window}

## User prompt
{context.prompt}

## Calendar events
{_format_calendar_events(calendar_events)}

## Obsidian notes
{_format_notes(obsidian_notes)}

## Goals
{goals or "No goals file found."}

## History (recent runs)
{history or "No prior runs."}

Return JSON only — no markdown fences, no explanation."""

    messages = [SystemMessage(content=system_prompt), HumanMessage(content=human_content)]
    response = await llm.ainvoke(messages)
    raw = str(response.content).strip()

    try:
        data = json.loads(raw)
        output = PrioritizerOutput(**data)
        logger.info("prioritizer_complete", item_count=len(output.items))
        return output
    except Exception as exc:
        logger.error("prioritizer_parse_error", error=str(exc), raw=raw[:500])
        raise
