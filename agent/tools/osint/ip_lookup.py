"""IP geolocation and information lookup."""

from __future__ import annotations

import httpx

from agent.tools.base import BaseTool, ToolResult


class IpLookupTool(BaseTool):
    @property
    def name(self) -> str:
        return "ip_lookup"

    @property
    def description(self) -> str:
        return "Get geolocation and network info for an IP address (uses free ip-api.com)."

    @property
    def parameters_schema(self) -> dict:
        return {
            "ip": {"type": "string", "required": True, "description": "IPv4 or IPv6 address"},
        }

    async def run(self, **kwargs) -> ToolResult:
        ip = kwargs.get("ip", "").strip()
        if not ip:
            return ToolResult(success=False, output="", error="IP address is required")

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"http://ip-api.com/json/{ip}?fields=66846719")
                resp.raise_for_status()
                data = resp.json()

            if data.get("status") == "fail":
                return ToolResult(success=False, output="", error=data.get("message", "Lookup failed"))

            lines = [
                f"IP: {data.get('query', ip)}",
                f"Country: {data.get('country', '?')} ({data.get('countryCode', '')})",
                f"Region: {data.get('regionName', '?')} ({data.get('region', '')})",
                f"City: {data.get('city', '?')}",
                f"ZIP: {data.get('zip', '?')}",
                f"Lat/Lon: {data.get('lat', '?')}, {data.get('lon', '?')}",
                f"Timezone: {data.get('timezone', '?')}",
                f"ISP: {data.get('isp', '?')}",
                f"Org: {data.get('org', '?')}",
                f"AS: {data.get('as', '?')}",
                f"Mobile: {data.get('mobile', '?')}",
                f"Proxy/VPN: {data.get('proxy', '?')}",
                f"Hosting: {data.get('hosting', '?')}",
            ]
            return ToolResult(success=True, output="\n".join(lines))

        except Exception as exc:
            return ToolResult(success=False, output="", error=f"IP lookup error: {exc}")
