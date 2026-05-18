"""WHOIS domain lookup tool."""

from __future__ import annotations

import asyncio
import shutil

from agent.tools.base import BaseTool, ToolResult


class WhoisLookupTool(BaseTool):
    @property
    def name(self) -> str:
        return "whois_lookup"

    @property
    def description(self) -> str:
        return "Perform a WHOIS lookup for a domain name. Returns registration info, registrar, dates, nameservers."

    @property
    def parameters_schema(self) -> dict:
        return {
            "domain": {"type": "string", "required": True, "description": "Domain name (e.g. example.com)"},
        }

    async def run(self, **kwargs) -> ToolResult:
        domain = kwargs.get("domain", "").strip()
        if not domain:
            return ToolResult(success=False, output="", error="Domain is required")

        if shutil.which("whois") is None:
            return await self._python_whois(domain)

        try:
            proc = await asyncio.create_subprocess_exec(
                "whois", domain,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
            out = stdout.decode(errors="replace")
            if not out.strip():
                out = stderr.decode(errors="replace") or "No WHOIS data returned"
            return ToolResult(success=True, output=out[:8000])
        except asyncio.TimeoutError:
            return ToolResult(success=False, output="", error="WHOIS lookup timed out")
        except Exception as exc:
            return ToolResult(success=False, output="", error=str(exc))

    async def _python_whois(self, domain: str) -> ToolResult:
        try:
            import whois as python_whois

            def _lookup():
                return python_whois.whois(domain)

            w = await asyncio.to_thread(_lookup)
            lines = []
            for key, val in (w or {}).items():
                if val is not None:
                    lines.append(f"{key}: {val}")
            return ToolResult(success=True, output="\n".join(lines) or "No data")
        except ImportError:
            return ToolResult(
                success=False, output="",
                error="Neither 'whois' CLI nor python-whois installed.",
            )
        except Exception as exc:
            return ToolResult(success=False, output="", error=str(exc))
