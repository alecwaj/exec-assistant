from datetime import datetime, timezone
from pathlib import Path

import frontmatter
import structlog

from exec_assistant.models import ObsidianNote, RunContext
from exec_assistant.sources.base import BaseSource

logger = structlog.get_logger(__name__)

# Notes not modified within this many days are deprioritised (still included if
# the vault is small, but sorted to the end).
_RECENCY_DAYS = 30
_MAX_NOTES = 80
_MAX_CONTENT_CHARS = 2000          # truncate long notes to keep context window sane


def _extract_tags(post: frontmatter.Post) -> list[str]:
    tags_raw = post.metadata.get("tags", [])
    if isinstance(tags_raw, str):
        return [t.strip() for t in tags_raw.split(",") if t.strip()]
    if isinstance(tags_raw, list):
        return [str(t) for t in tags_raw]
    return []


def _note_matches_filters(
    note_path: Path,
    vault_root: Path,
    tags: list[str],
    folder_filter: str | None,
    tag_filter: str | None,
) -> bool:
    if folder_filter:
        relative = note_path.relative_to(vault_root)
        if not str(relative).startswith(folder_filter.strip("/")):
            return False
    if tag_filter and tag_filter not in tags:
        return False
    return True


class ObsidianSource(BaseSource):
    def __init__(self, vault_path: Path) -> None:
        self._vault_path = vault_path

    async def load(self, context: RunContext) -> list[ObsidianNote]:
        if not self._vault_path.exists():
            logger.error("obsidian_vault_not_found", path=str(self._vault_path))
            return []

        md_files = sorted(
            self._vault_path.rglob("*.md"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,  # most recently modified first
        )

        notes: list[ObsidianNote] = []
        for md_file in md_files:
            # Skip hidden files and Obsidian system files
            if any(part.startswith(".") for part in md_file.parts):
                continue

            try:
                post = frontmatter.load(str(md_file))
            except Exception as exc:
                logger.warning("obsidian_parse_error", path=str(md_file), error=str(exc))
                continue

            tags = _extract_tags(post)

            if not _note_matches_filters(
                md_file,
                self._vault_path,
                tags,
                context.obsidian_folder_filter,
                context.obsidian_tag_filter,
            ):
                continue

            content = str(post.content).strip()
            if len(content) > _MAX_CONTENT_CHARS:
                content = content[:_MAX_CONTENT_CHARS] + "\n\n[…truncated]"

            modified_at: datetime | None = None
            try:
                mtime = md_file.stat().st_mtime
                modified_at = datetime.fromtimestamp(mtime, tz=timezone.utc)
            except OSError:
                pass

            notes.append(
                ObsidianNote(
                    path=str(md_file.relative_to(self._vault_path)),
                    title=md_file.stem,
                    content=content,
                    tags=tags,
                    modified_at=modified_at,
                    frontmatter=dict(post.metadata),
                )
            )

            if len(notes) >= _MAX_NOTES:
                break

        logger.info(
            "obsidian_loaded",
            note_count=len(notes),
            folder_filter=context.obsidian_folder_filter,
            tag_filter=context.obsidian_tag_filter,
        )
        return notes
