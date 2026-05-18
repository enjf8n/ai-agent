"""Base class for all agent tools."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ToolResult:
    """Wrapper for tool execution results."""

    success: bool
    output: str
    error: str = ""


class BaseTool(ABC):
    """Every tool must declare its name, description, and parameter schema."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier used by the LLM to call this tool."""

    @property
    @abstractmethod
    def description(self) -> str:
        """One-line explanation shown to the LLM."""

    @property
    @abstractmethod
    def parameters_schema(self) -> dict:
        """JSON-Schema-style dict describing expected input keys."""

    @abstractmethod
    async def run(self, **kwargs) -> ToolResult:
        """Execute the tool and return a structured result."""
