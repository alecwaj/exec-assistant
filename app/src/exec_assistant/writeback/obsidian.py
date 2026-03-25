from datetime import datetime
from pathlib import Path

import structlog

from exec_assistant.models import WriteBackAction

logger = structlog.get_logger(__name__)


def append_to_note(action: WriteBackAction, vault_path: Path, dry_run: bool = False) -> str:
    """Append content to an existing Obsidian note. Returns the note path."""
    if not action.note_path or not action.note_content:
        raise ValueError("append_obsidian_note requires note_path and note_content")

    note_file = vault_path / action.note_path
    if not note_file.exists():
        raise FileNotFoundError(f"Note not found: {action.note_path}")

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    appended = f"\n\n---\n*Added by exec-assistant {timestamp}*\n\n{action.note_content}"

    if dry_run:
        logger.info("dry_run_obsidian_append", path=action.note_path, content_preview=appended[:100])
        return f"[dry run] would append to {action.note_path}"

    with note_file.open("a", encoding="utf-8") as f:
        f.write(appended)

    logger.info("obsidian_note_appended", path=action.note_path)
    return action.note_path


def create_note(action: WriteBackAction, vault_path: Path, dry_run: bool = False) -> str:
    """Create a new Obsidian note. Returns the note path."""
    if not action.note_title or not action.note_content:
        raise ValueError("create_obsidian_note requires note_title and note_content")

    folder = action.note_folder or ""
    safe_title = action.note_title.replace("/", "-").replace(":", "-")
    relative_path = Path(folder) / f"{safe_title}.md" if folder else Path(f"{safe_title}.md")
    note_file = vault_path / relative_path

    note_file.parent.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d")
    content = f"# {action.note_title}\n\n*Created by exec-assistant {timestamp}*\n\n{action.note_content}"

    if dry_run:
        logger.info("dry_run_obsidian_create", path=str(relative_path))
        return f"[dry run] would create {relative_path}"

    note_file.write_text(content, encoding="utf-8")
    logger.info("obsidian_note_created", path=str(relative_path))
    return str(relative_path)
