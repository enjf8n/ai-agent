"""Execute shell commands with a safety allowlist."""

from __future__ import annotations

import asyncio
import shlex

from agent.tools.base import BaseTool, ToolResult

MAX_OUTPUT_LEN = 10_000


class ShellExecTool(BaseTool):
    def __init__(self, allowed_commands: list[str] | None = None):
        self._allowed = set(allowed_commands or [])

    @property
    def name(self) -> str:
        return "shell_exec"

    @property
    def description(self) -> str:
        return (
            "Run a shell command on the local system. "
            "Use for OSINT tools (whois, dig, nmap, sherlock, etc.), "
            "file operations, and running scripts."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "command": {"type": "string", "required": True, "description": "Shell command to execute"},
            "timeout": {"type": "integer", "required": False, "description": "Timeout in seconds (default 60)"},
        }

    async def run(self, **kwargs) -> ToolResult:
        command = kwargs.get("command", "")
        timeout = int(kwargs.get("timeout", 60))

        if not command:
            return ToolResult(success=False, output="", error="Command is required")

        try:
            parts = shlex.split(command)
        except ValueError as exc:
            return ToolResult(success=False, output="", error=f"Invalid command: {exc}")

        base_cmd = parts[0].split("/")[-1] if parts else ""

        if self._allowed and base_cmd not in self._allowed:
            return ToolResult(
                success=False,
                output="",
                error=(
                    f"Command '{base_cmd}' is not in the allowlist. "
                    f"Allowed: {', '.join(sorted(self._allowed))}"
                ),
            )

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)

            out = stdout.decode(errors="replace")
            err = stderr.decode(errors="replace")

            if len(out) > MAX_OUTPUT_LEN:
                out = out[:MAX_OUTPUT_LEN] + "\n... [truncated]"
            if len(err) > MAX_OUTPUT_LEN:
                err = err[:MAX_OUTPUT_LEN] + "\n... [truncated]"

            combined = ""
            if out:
                combined += out
            if err:
                combined += f"\n[stderr]\n{err}"

            return ToolResult(
                success=proc.returncode == 0,
                output=combined or "(no output)",
                error="" if proc.returncode == 0 else f"Exit code {proc.returncode}",
            )
        except asyncio.TimeoutError:
            return ToolResult(success=False, output="", error=f"Command timed out after {timeout}s")
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Execution error: {exc}")
