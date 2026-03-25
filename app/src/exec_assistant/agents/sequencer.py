import json
from pathlib import Path

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from exec_assistant.models import (
    CalendarEvent,
    GapOutput,
    PrioritizerOutput,
    RunContext,
    SequencerOutput,
)

logger = structlog.get_logger(__name__)

_PROMPT_PATH = Path(__file__).parent / "prompts" / "sequencer.md"


def _format_priority_items(output: PrioritizerOutput) -> str:
    lines = []
    for item in output.items:
        lines.append(
            f"- [{item.urgency}u/{item.importance}i] {item.title} "
            f"(source: {item.source}) — {item.rationale}"
        )
    return "\n".join(lines) or "None."


def _format_gaps(output: GapOutput) -> str:
    if not output.gaps:
        return "No gaps identified."
    lines = []
    for gap in output.gaps:
        lines.append(f"- [{gap.gap_type}] {gap.title}: {gap.suggested_action}")
    return "\n".join(lines)


def _format_calendar(events: list[CalendarEvent]) -> str:
    if not events:
        return "No scheduled events."
    return "\n".join(
        f"- [{e.start.strftime('%H:%M')}–{e.end.strftime('%H:%M')}] {e.title}"
        for e in events
    )


async def run_sequencer(
    context: RunContext,
    prioritizer_output: PrioritizerOutput,
    gap_output: GapOutput,
    calendar_events: list[CalendarEvent],
    llm: ChatAnthropic,
) -> SequencerOutput:
    system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")

    human_content = f"""## User prompt (check this for write-back directives)
{context.prompt}

## Time window
{context.time_window} (parsed as: {prioritizer_output.time_window_parsed})

## Prioritised items
{_format_priority_items(prioritizer_output)}

## Gaps
{_format_gaps(gap_output)}

## Scheduled events (already blocking time)
{_format_calendar(calendar_events)}

Return JSON only — no markdown fences, no explanation."""

    messages = [SystemMessage(content=system_prompt), HumanMessage(content=human_content)]
    response = await llm.ainvoke(messages)
    raw = str(response.content).strip()

    try:
        data = json.loads(raw)
        output = SequencerOutput(**data)
        logger.info(
            "sequencer_complete",
            block_count=len(output.time_blocks),
            writeback_count=len(output.write_back_actions),
        )
        return output
    except Exception as exc:
        logger.error("sequencer_parse_error", error=str(exc), raw=raw[:500])
        raise
