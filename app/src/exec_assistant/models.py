from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Run context (passed to every chain)
# ---------------------------------------------------------------------------

class RunContext(BaseModel):
    prompt: str
    time_window: str                         # e.g. "next 2 hours", "today", "next 30 minutes"
    requested_at: datetime = Field(default_factory=datetime.now)
    obsidian_folder_filter: str | None = None
    obsidian_tag_filter: str | None = None


# ---------------------------------------------------------------------------
# Source payloads
# ---------------------------------------------------------------------------

class CalendarEvent(BaseModel):
    title: str
    start: datetime
    end: datetime
    description: str | None = None
    location: str | None = None
    calendar_id: str | None = None


class ObsidianNote(BaseModel):
    path: str                                # relative to vault root
    title: str
    content: str
    tags: list[str] = Field(default_factory=list)
    modified_at: datetime | None = None
    frontmatter: dict = Field(default_factory=dict)


class SourceBundle(BaseModel):
    calendar_events: list[CalendarEvent] = Field(default_factory=list)
    obsidian_notes: list[ObsidianNote] = Field(default_factory=list)
    goals: str = ""
    history_summary: str = ""


# ---------------------------------------------------------------------------
# Chain 1: Prioritizer
# ---------------------------------------------------------------------------

class PriorityItem(BaseModel):
    title: str
    urgency: int = Field(ge=1, le=5, description="1=low, 5=critical")
    importance: int = Field(ge=1, le=5, description="1=low, 5=high impact")
    source: Literal["calendar", "obsidian", "goals", "inferred"]
    source_ref: str | None = None           # note path or event title
    rationale: str


class PrioritizerOutput(BaseModel):
    items: list[PriorityItem]
    time_window_parsed: str                  # agent's interpretation of the window


# ---------------------------------------------------------------------------
# Chain 2: Gap Detector
# ---------------------------------------------------------------------------

class GapItem(BaseModel):
    title: str
    gap_type: Literal["forgotten", "untracked", "deferred", "blocked"]
    context: str
    suggested_action: str


class GapOutput(BaseModel):
    gaps: list[GapItem]


# ---------------------------------------------------------------------------
# Chain 3: Sequencer
# ---------------------------------------------------------------------------

class WriteBackAction(BaseModel):
    action_type: Literal["create_calendar_event", "append_obsidian_note", "create_obsidian_note", "send_email", "draft_email"]
    triggered_by: str                        # which directive in the prompt triggered this

    # Calendar fields
    event_title: str | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    event_description: str | None = None

    # Obsidian fields
    note_path: str | None = None             # relative to vault root
    note_title: str | None = None
    note_content: str | None = None
    note_folder: str | None = None

    # Email fields
    email_to: str | None = None
    email_subject: str | None = None
    email_body: str | None = None


class TimeBlock(BaseModel):
    start_offset_minutes: int               # minutes from now
    duration_minutes: int
    task: str
    rationale: str
    source_items: list[str] = Field(default_factory=list)  # titles from prioritizer/gap


class SequencerOutput(BaseModel):
    time_blocks: list[TimeBlock]
    write_back_actions: list[WriteBackAction] = Field(default_factory=list)
    summary: str                            # 2-3 sentence plain-English summary


# ---------------------------------------------------------------------------
# Full pipeline output
# ---------------------------------------------------------------------------

class PipelineOutput(BaseModel):
    context: RunContext
    sources: SourceBundle
    prioritizer: PrioritizerOutput
    gaps: GapOutput
    sequence: SequencerOutput
    model: str
    cost_usd: float
    run_duration_seconds: float
    run_id: str
