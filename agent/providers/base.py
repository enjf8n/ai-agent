"""Abstract base class for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncIterator


class BaseLLMProvider(ABC):
    """Interface every LLM backend must implement."""

    @abstractmethod
    async def generate(
        self,
        messages: list[dict],
        temperature: float = 0.3,
    ) -> str:
        """Return a complete response for *messages*."""

    @abstractmethod
    async def generate_stream(
        self,
        messages: list[dict],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Yield tokens one-by-one."""

    @abstractmethod
    def model_name(self) -> str:
        """Currently selected model identifier."""
