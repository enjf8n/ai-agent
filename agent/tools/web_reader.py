"""Fetch and extract readable text from a web page."""

from __future__ import annotations

import re

import httpx

from agent.tools.base import BaseTool, ToolResult

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*",
}

MAX_TEXT_LEN = 12_000


class WebReaderTool(BaseTool):
    @property
    def name(self) -> str:
        return "web_reader"

    @property
    def description(self) -> str:
        return "Fetch a web page and extract its text content. Good for reading articles, documentation, etc."

    @property
    def parameters_schema(self) -> dict:
        return {
            "url": {"type": "string", "required": True, "description": "Full URL to fetch"},
        }

    async def run(self, **kwargs) -> ToolResult:
        url = kwargs.get("url", "")
        if not url:
            return ToolResult(success=False, output="", error="URL is required")

        try:
            async with httpx.AsyncClient(
                timeout=20, follow_redirects=True, headers=_HEADERS
            ) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                html = resp.text

            text = _html_to_text(html)
            if len(text) > MAX_TEXT_LEN:
                text = text[:MAX_TEXT_LEN] + "\n\n... [truncated]"

            return ToolResult(success=True, output=f"Content from {url}:\n\n{text}")

        except httpx.HTTPStatusError as exc:
            return ToolResult(
                success=False, output="", error=f"HTTP {exc.response.status_code}: {url}"
            )
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Fetch error: {exc}")


def _html_to_text(html_str: str) -> str:
    """Minimal HTML-to-text without heavy deps (BeautifulSoup optional)."""
    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html_str, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
    except ImportError:
        text = re.sub(r"<script[^>]*>.*?</script>", "", html_str, flags=re.S)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines)
