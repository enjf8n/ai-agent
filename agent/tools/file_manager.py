"""File operations: read, write, list, create projects."""

from __future__ import annotations

import os
from pathlib import Path

from agent.tools.base import BaseTool, ToolResult

MAX_READ_LEN = 15_000


class FileManagerTool(BaseTool):
    def __init__(self, workspace_dir: str = "./workspace"):
        self._workspace = Path(workspace_dir).resolve()
        self._workspace.mkdir(parents=True, exist_ok=True)

    @property
    def name(self) -> str:
        return "file_manager"

    @property
    def description(self) -> str:
        return (
            "Manage files in the workspace. Actions: read, write, list, mkdir. "
            "Use to create websites, scripts, reports, etc."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "action": {
                "type": "string",
                "required": True,
                "description": "One of: read, write, list, mkdir",
            },
            "path": {
                "type": "string",
                "required": True,
                "description": "Relative path inside workspace",
            },
            "content": {
                "type": "string",
                "required": False,
                "description": "File content (for write action)",
            },
        }

    def _safe_path(self, rel: str) -> Path | None:
        """Resolve and validate that the path stays inside the workspace."""
        target = (self._workspace / rel).resolve()
        if not str(target).startswith(str(self._workspace)):
            return None
        return target

    async def run(self, **kwargs) -> ToolResult:
        action = kwargs.get("action", "")
        path = kwargs.get("path", "")
        content = kwargs.get("content", "")

        if not action or not path:
            return ToolResult(success=False, output="", error="action and path are required")

        target = self._safe_path(path)
        if target is None:
            return ToolResult(success=False, output="", error="Path escapes workspace boundary")

        if action == "read":
            return self._read(target)
        if action == "write":
            return self._write(target, content)
        if action == "list":
            return self._list(target)
        if action == "mkdir":
            return self._mkdir(target)
        return ToolResult(success=False, output="", error=f"Unknown action: {action}")

    def _read(self, target: Path) -> ToolResult:
        if not target.is_file():
            return ToolResult(success=False, output="", error=f"File not found: {target.name}")
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
            if len(text) > MAX_READ_LEN:
                text = text[:MAX_READ_LEN] + "\n... [truncated]"
            return ToolResult(success=True, output=text)
        except Exception as exc:
            return ToolResult(success=False, output="", error=str(exc))

    def _write(self, target: Path, content: str) -> ToolResult:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return ToolResult(
                success=True,
                output=f"Written {len(content)} chars to {target.relative_to(self._workspace)}",
            )
        except Exception as exc:
            return ToolResult(success=False, output="", error=str(exc))

    def _list(self, target: Path) -> ToolResult:
        if not target.exists():
            return ToolResult(success=False, output="", error="Path does not exist")
        if target.is_file():
            st = target.stat()
            return ToolResult(success=True, output=f"{target.name}  ({st.st_size} bytes)")

        entries: list[str] = []
        for item in sorted(target.iterdir()):
            kind = "DIR " if item.is_dir() else "FILE"
            size = item.stat().st_size if item.is_file() else ""
            entries.append(f"  {kind}  {item.name}" + (f"  ({size} B)" if size else ""))
        return ToolResult(
            success=True,
            output=f"Contents of {target.relative_to(self._workspace)}:\n" + "\n".join(entries) if entries else "Directory is empty",
        )

    def _mkdir(self, target: Path) -> ToolResult:
        try:
            target.mkdir(parents=True, exist_ok=True)
            return ToolResult(
                success=True,
                output=f"Created directory: {target.relative_to(self._workspace)}",
            )
        except Exception as exc:
            return ToolResult(success=False, output="", error=str(exc))
