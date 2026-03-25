from pathlib import Path

import structlog

from exec_assistant.models import RunContext
from exec_assistant.sources.base import BaseSource

logger = structlog.get_logger(__name__)


class GoalsSource(BaseSource):
    def __init__(self, goals_file: Path) -> None:
        self._goals_file = goals_file

    async def load(self, context: RunContext) -> str:
        if not self._goals_file.exists():
            logger.warning("goals_file_not_found", path=str(self._goals_file))
            return ""
        content = self._goals_file.read_text(encoding="utf-8").strip()
        logger.info("goals_loaded", chars=len(content))
        return content
