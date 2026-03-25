from abc import ABC, abstractmethod

from exec_assistant.models import RunContext


class BaseSource(ABC):
    @abstractmethod
    async def load(self, context: RunContext) -> object:
        """Load and return source data for the given run context."""
        ...
