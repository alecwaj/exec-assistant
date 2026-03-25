<briefing>

  <context-acquisition>
    <instruction>Before taking any action on the Exec Assistant, acquire context in this order.</instruction>
    <step order="1" file="docs/SPEC.md">Read the M1 spec — acceptance criteria in Section 6 are the definition of done.</step>
    <step order="2" file="app/src/exec_assistant/pipeline.py">Read the pipeline orchestrator — start here for all changes.</step>
    <step order="3" file="context/goals.md">Read the user's current goals — this is the live context file.</step>
  </context-acquisition>

  <system-overview>
    The Exec Assistant is a deterministic 3-chain pipeline (Prioritizer → Gap → Sequencer).
    It is not an agentic loop. It runs on-demand via CLI or Telegram.
    Write-back actions (calendar, Obsidian, email) are conditional on explicit user directives in the prompt.
    The user is the only person this serves. All output is personal and private.
  </system-overview>

  <app-context>
    <path location="app/src/exec_assistant/pipeline.py">Pipeline orchestrator — start here</path>
    <path location="app/src/exec_assistant/agents/">Three chains: prioritizer, gap, sequencer</path>
    <path location="app/src/exec_assistant/sources/">Four sources: calendar, obsidian, goals, history</path>
    <path location="app/src/exec_assistant/writeback/">Write-back handlers: calendar, obsidian, email</path>
    <path location="app/src/exec_assistant/delivery/">Delivery: telegram, email</path>
    <path location="context/goals.md">User's goals — read by the goals source at runtime</path>
  </app-context>

  <rules>
    <rule id="1">Use Claude Opus 4.6 (claude-opus-4-6) as the default model.</rule>
    <rule id="2">Never write back (calendar/obsidian/email) without an explicit directive in the user's prompt.</rule>
    <rule id="3">Obsidian reads the whole vault by default. --folder and --tag flags narrow the scope.</rule>
    <rule id="4">All secrets come from .env — no hardcoded credentials anywhere.</rule>
    <rule id="5">When making changes, verify the spec's acceptance criteria (SPEC.md Section 6) still pass.</rule>
    <rule id="6">The three chains run sequentially. Each chain's output is input to the next.</rule>
  </rules>

</briefing>
