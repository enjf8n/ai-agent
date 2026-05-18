"""DNS lookup tool."""

from __future__ import annotations

import asyncio

from agent.tools.base import BaseTool, ToolResult


class DnsLookupTool(BaseTool):
    @property
    def name(self) -> str:
        return "dns_lookup"

    @property
    def description(self) -> str:
        return (
            "Perform DNS lookups for a domain. Supports record types: A, AAAA, MX, NS, TXT, CNAME, SOA."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "domain": {"type": "string", "required": True, "description": "Domain name"},
            "record_type": {
                "type": "string",
                "required": False,
                "description": "DNS record type (default: A). Options: A, AAAA, MX, NS, TXT, CNAME, SOA",
            },
        }

    async def run(self, **kwargs) -> ToolResult:
        domain = kwargs.get("domain", "").strip()
        record_type = kwargs.get("record_type", "A").strip().upper()

        if not domain:
            return ToolResult(success=False, output="", error="Domain is required")

        allowed_types = {"A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA", "ANY"}
        if record_type not in allowed_types:
            return ToolResult(
                success=False, output="",
                error=f"Unsupported record type. Use: {', '.join(sorted(allowed_types))}",
            )

        try:
            proc = await asyncio.create_subprocess_exec(
                "dig", "+noall", "+answer", "+authority", domain, record_type,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
            out = stdout.decode(errors="replace").strip()
            if not out:
                return ToolResult(success=True, output=f"No {record_type} records found for {domain}")
            return ToolResult(success=True, output=f"DNS {record_type} records for {domain}:\n{out}")
        except FileNotFoundError:
            return await self._nslookup_fallback(domain, record_type)
        except asyncio.TimeoutError:
            return ToolResult(success=False, output="", error="DNS lookup timed out")
        except Exception as exc:
            return ToolResult(success=False, output="", error=str(exc))

    async def _nslookup_fallback(self, domain: str, record_type: str) -> ToolResult:
        try:
            proc = await asyncio.create_subprocess_exec(
                "nslookup", f"-type={record_type}", domain,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
            return ToolResult(success=True, output=stdout.decode(errors="replace"))
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"DNS lookup failed: {exc}")
