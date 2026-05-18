"""Execute Python code in a subprocess."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from agent.tools.base import BaseTool, ToolResult

MAX_OUTPUT_LEN = 10_000


class CodeRunnerTool(BaseTool):
    def __init__(self, workspace_dir: str = "./workspace"):
        self._workspace = Path(workspace_dir).resolve()

    @property
    def name(self) -> str:
        return "code_runner"

    @property
    def description(self) -> str:
        return "Execute Python code. Use for data processing, creating custom OSINT scripts, calculations, etc."

    @property
    def parameters_schema(self) -> dict:
        return {
            "code": {"type": "string", "required": True, "description": "Python code to execute"},
            "timeout": {"type": "integer", "required": False, "description": "Timeout in seconds (default 30)"},
        }

    async def run(self, **kwargs) -> ToolResult:
        code = kwargs.get("code", "")
        timeout = int(kwargs.get("timeout", 30))

        if not code:
            return ToolResult(success=False, output="", error="Code is required")

        self._workspace.mkdir(parents=True, exist_ok=True)

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".py",
            dir=str(self._workspace),
            delete=False,
        ) as f:
            f.write(code)
            script_path = f.name

        try:
            proc = await asyncio.create_subprocess_exec(
                "python3",
                script_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(self._workspace),
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)

            out = stdout.decode(errors="replace")
            err = stderr.decode(errors="replace")

            if len(out) > MAX_OUTPUT_LEN:
                out = out[:MAX_OUTPUT_LEN] + "\n... [truncated]"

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
            return ToolResult(success=False, output="", error=f"Execution timed out after {timeout}s")
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Execution error: {exc}")
        finally:
            Path(script_path).unlink(missing_ok=True)
