# Exec Assistant — M1 Spec

**Status:** IN PROGRESS
**Owner:** @alecjames
**Last Updated:** 2026-03-24

---

## 1. Problem Statement

You have commitments distributed across Google Calendar, an Obsidian vault, and your own goals — but no single system that tells you what to do *next* given a specific time window. The gap is not information access, it is sequencing. You need an agent that reads all three sources and tells you: what is most pressing, what you are forgetting, and what is the best use of this specific block of time.

---

## 2. Scope

**In scope (M1):**
- Read Google Calendar events within a user-specified time window
- Read Obsidian vault (whole vault, with optional folder/tag filter)
- Read goals from a static `context/goals.md` file
- Run three sequential LLM chains: Prioritizer → Gap → Sequencer
- Deliver output via Telegram bot and CLI
- Write back to: Google Calendar (create events), Obsidian (append/create notes), Gmail (draft/send replies)
- IMAP listener for email replies as follow-up input
- Telegram reply handler for follow-up queries

**Out of scope (M1):**
- Multi-user support
- Web UI
- Proactive push (no cron in M1 — on-demand only)
- Integration with Linear, Notion, or other tools

---

## 3. Scope Boundary

The agent advises and acts on explicit write-back instructions. It does not autonomously restructure your calendar or delete anything. Every write-back action is surfaced to you before execution unless you include a directive like "block it" or "add to notes" in your prompt.

---

## 4. Data Flow

```
User prompt ("next 2 hours")
         ↓
[Sources pulled in parallel]
  Google Calendar → events in window
  Obsidian vault  → relevant notes (filtered by recency + optional folder/tag)
  Goals file      → goals.md content
  History         → last 3 run outputs
         ↓
[Chain 1: Prioritizer]
  Input:  all sources + time window
  Output: ranked list of pressing items with urgency + importance scores
         ↓
[Chain 2: Gap Detector]
  Input:  prioritizer output + goals + obsidian notes
  Output: list of forgotten/untracked commitments
         ↓
[Chain 3: Sequencer]
  Input:  all above + user prompt
  Output: time-block recommendations + conditional write-back actions
         ↓
[Delivery]
  Telegram: structured message reply
  CLI: rich-formatted terminal output
  Email: SMTP send (if triggered)
         ↓
[Write-back — conditional on prompt]
  Google Calendar: create/update event
  Obsidian: append to existing note or create new
  Gmail: draft and send reply
```

---

## 5. Entry Points

| Entry | How | Example |
|---|---|---|
| CLI | `exec-assistant ask "next 2 hours"` | One-shot query |
| CLI | `exec-assistant bot` | Start Telegram bot (blocking) |
| CLI | `exec-assistant email-listen` | Start IMAP listener (blocking) |
| Telegram | Send any message to bot | "What should I focus on today?" |
| Email | Reply to a prior agent email | "Add the 3pm block to my calendar" |

---

## 6. Acceptance Criteria

1. `ask "next 30 minutes"` returns a sequenced response within 30 seconds
2. Prioritizer output contains at least one item sourced from calendar AND one from Obsidian
3. Gap chain surfaces at least one item not already in the Prioritizer output
4. Sequencer produces time blocks that sum to ≤ the requested window
5. `--folder` and `--tag` flags correctly filter Obsidian notes
6. Telegram bot receives a message, runs the pipeline, and replies in the same thread
7. Write-back: "block it" directive creates a Google Calendar event with correct title + time
8. Write-back: "add to notes" appends to the correct Obsidian file
9. Write-back: "draft reply" returns a sendable email draft via Telegram/CLI
10. Email reply triggers a new pipeline run with the reply content as the prompt
11. Cost per run logged to structured JSON output
12. All secrets via `.env`, no hardcoded credentials

---

## 7. Models and Dependencies

```
Python 3.11+
langchain-core, langchain-anthropic   — LLM chains
google-api-python-client              — Google Calendar
google-auth-oauthlib                  — OAuth2 flow
python-telegram-bot                   — Telegram bot
python-frontmatter                    — Obsidian vault parsing
imapclient                            — IMAP email listener
pydantic, pydantic-settings           — models + config
click, rich                           — CLI
structlog                             — logging
```

---

## 8. File Map

```
exec-assistant/
├── AGENTS.md
├── docs/
│   ├── SPEC.md                    ← this file
│   └── IMPLEMENTATION-PLAN.md
├── app/
│   ├── .env.example
│   ├── pyproject.toml
│   └── src/exec_assistant/
│       ├── pipeline.py
│       ├── config.py
│       ├── models.py
│       ├── agents/
│       │   ├── prioritizer.py
│       │   ├── gap.py
│       │   ├── sequencer.py
│       │   └── prompts/
│       │       ├── prioritizer.md
│       │       ├── gap.md
│       │       └── sequencer.md
│       ├── sources/
│       │   ├── base.py
│       │   ├── calendar.py
│       │   ├── obsidian.py
│       │   ├── goals.py
│       │   └── history.py
│       ├── writeback/
│       │   ├── calendar.py
│       │   ├── obsidian.py
│       │   └── email.py
│       ├── delivery/
│       │   ├── telegram.py
│       │   └── email.py
│       └── cli.py
├── context/
│   └── goals.md
└── tests/
```
