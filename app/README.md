# Exec Assistant

Personal executive assistant: 3-chain LLM pipeline that reads Google Calendar, your Obsidian vault, and your goals file — then tells you what to do, what you're forgetting, and the best use of your time.

## Quick start

```bash
cd app
python -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env
# edit .env with your credentials
exec-assistant ask "next 2 hours"
```

## Commands

| Command | What it does |
|---|---|
| `exec-assistant ask "next 2 hours"` | One-shot query |
| `exec-assistant ask "today" --folder Projects` | Filter Obsidian to a folder |
| `exec-assistant ask "next 30 minutes" --tag active` | Filter Obsidian by tag |
| `exec-assistant ask "..." --json-output` | Raw JSON output |
| `exec-assistant bot` | Start Telegram bot (blocking) |
| `exec-assistant email-listen` | Start IMAP email listener (blocking) |

## Telegram usage

Send any message to the bot. Time window is inferred or specified with a prefix:

```
next 2 hours: what should I do?
today: what am I forgetting?
block the 3pm slot for deep work
```

Replies to agent emails also re-trigger the pipeline with the reply as the prompt.

## Google Calendar setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → enable the Google Calendar API
3. Create OAuth2 credentials (Desktop app) → download as `credentials.json`
4. Set `GOOGLE_CREDENTIALS_PATH=path/to/credentials.json` in `.env`
5. On first run, a browser window opens for OAuth consent — token is saved automatically

## Gmail setup

1. Enable 2-factor authentication on your Google account
2. Go to https://myaccount.google.com/apppasswords
3. Create an App Password for "Mail"
4. Set `EMAIL_APP_PASSWORD` in `.env` — use the 16-char app password, not your account password
5. Enable IMAP in Gmail Settings → Forwarding and POP/IMAP

## Telegram bot setup

1. Message [@BotFather](https://t.me/BotFather) on Telegram → `/newbot`
2. Copy the token into `TELEGRAM_BOT_TOKEN` in `.env`

## Write-back directives

Include these phrases in your prompt to trigger actions:

| Phrase | Action |
|---|---|
| "block it" / "add to calendar" | Creates a Google Calendar event |
| "add to notes" / "note that" | Appends to or creates an Obsidian note |
| "draft reply" | Returns an email draft (does not send) |
| "send email to X" | Sends an email via Gmail |

## Goals file

Edit `context/goals.md` directly — the agent reads it on every run. No special format required.

## Environment variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | Your Anthropic API key |
| `ANTHROPIC_MODEL` | No | Defaults to `claude-opus-4-6` |
| `GOOGLE_CREDENTIALS_PATH` | Yes | Path to OAuth2 credentials.json |
| `OBSIDIAN_VAULT_PATH` | Yes | Absolute path to Obsidian vault |
| `TELEGRAM_BOT_TOKEN` | Yes (for bot) | From @BotFather |
| `EMAIL_ADDRESS` | Yes (for email) | Your Gmail address |
| `EMAIL_APP_PASSWORD` | Yes (for email) | Gmail App Password |
| `DEFAULT_TIME_WINDOW` | No | Fallback window (default: `today`) |
| `DRY_RUN` | No | If `true`, skips all write-back actions |
