import json
from pathlib import Path

import structlog
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from exec_assistant.models import GapOutput, ObsidianNote, PrioritizerOutput, RunContext

logger = structlog.get_logger(__name__)

_PROMPT_PATH = Path(__file__).parent / "prompts" / "gap.md"


async def run_gap(
    context: RunContext,
    prioritizer_output: PrioritizerOutput,
    obsidian_notes: list[ObsidianNote],
    goals: str,
    llm: ChatAnthropic,
) -> GapOutput:
    system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")

    prioritized_titles = "\n".join(f"- {item.title}" for item in prioritizer_output.items)
    notes_sample = "\n\n".join(
        f"### {n.title}\n{n.content[:400]}" for n in obsidian_notes[:20]
    )

    human_content = f"""## Already prioritised (do not duplicate these)
{prioritized_titles}

## Goals
{goals or "No goals file found."}

## Obsidian notes
{notes_sample or "No notes loaded."}

Return JSON only — no markdown fences, no explanation."""

    messages = [SystemMessage(content=system_prompt), HumanMessage(content=human_content)]
    response = await llm.ainvoke(messages)
    raw = str(response.content).strip()

    try:
        data = json.loads(raw)
        output = GapOutput(**data)
        logger.info("gap_complete", gap_count=len(output.gaps))
        return output
    except Exception as exc:
        logger.error("gap_parse_error", error=str(exc), raw=raw[:500])
        raise
