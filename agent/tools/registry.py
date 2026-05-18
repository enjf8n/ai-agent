"""Tool registry — discovers and stores all available tools."""

from __future__ import annotations

from agent.tools.base import BaseTool


class ToolRegistry:
    """Central catalogue of tools the agent can invoke."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def all_tools(self) -> list[BaseTool]:
        return list(self._tools.values())

    def tool_descriptions(self) -> str:
        """Format a block the LLM can read to know which tools exist."""
        lines: list[str] = []
        for t in self._tools.values():
            params = ", ".join(
                f'{k} ({v.get("type", "string")}{"*" if v.get("required") else ""})'
                for k, v in t.parameters_schema.items()
            )
            lines.append(f"- **{t.name}**({params}): {t.description}")
        return "\n".join(lines)
