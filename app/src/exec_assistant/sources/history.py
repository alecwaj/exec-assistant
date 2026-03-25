import json
from pathlib import Path

import structlog

from exec_assistant.models import RunContext
from exec_assistant.sources.base import BaseSource

logger = structlog.get_logger(__name__)

_MAX_HISTORY_RUNS = 3


class HistorySource(BaseSource):
    def __init__(self, history_dir: Path) -> None:
        self._history_dir = history_dir

    async def load(self, context: RunContext) -> str:
        if not self._history_dir.exists():
            return ""

        report_files = sorted(
            self._history_dir.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )[:_MAX_HISTORY_RUNS]

        summaries: list[str] = []
        for report_file in report_files:
            try:
                data = json.loads(report_file.read_text(encoding="utf-8"))
                summary = data.get("sequence", {}).get("summary", "")
                run_id = data.get("run_id", report_file.stem)
                requested_at = data.get("context", {}).get("requested_at", "")
                if summary:
                    summaries.append(f"[{requested_at} / {run_id}] {summary}")
            except Exception as exc:
                logger.warning("history_parse_error", file=str(report_file), error=str(exc))

        result = "\n\n".join(summaries)
        logger.info("history_loaded", run_count=len(summaries))
        return result
