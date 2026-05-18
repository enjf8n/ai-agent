"""Search for a username across popular platforms (public profiles only)."""

from __future__ import annotations

import asyncio

import httpx

from agent.tools.base import BaseTool, ToolResult

PLATFORMS = {
    "GitHub": "https://github.com/{username}",
    "Twitter/X": "https://x.com/{username}",
    "Instagram": "https://www.instagram.com/{username}/",
    "Reddit": "https://www.reddit.com/user/{username}",
    "LinkedIn": "https://www.linkedin.com/in/{username}",
    "YouTube": "https://www.youtube.com/@{username}",
    "TikTok": "https://www.tiktok.com/@{username}",
    "Pinterest": "https://www.pinterest.com/{username}/",
    "Medium": "https://medium.com/@{username}",
    "Dev.to": "https://dev.to/{username}",
    "Telegram": "https://t.me/{username}",
    "Twitch": "https://www.twitch.tv/{username}",
    "VK": "https://vk.com/{username}",
    "GitLab": "https://gitlab.com/{username}",
    "HackerOne": "https://hackerone.com/{username}",
    "Keybase": "https://keybase.io/{username}",
}

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}


class UsernameSearchTool(BaseTool):
    @property
    def name(self) -> str:
        return "username_search"

    @property
    def description(self) -> str:
        return "Check if a username exists on popular social platforms (GitHub, Twitter, Instagram, Reddit, etc.)."

    @property
    def parameters_schema(self) -> dict:
        return {
            "username": {"type": "string", "required": True, "description": "Username to search for"},
        }

    async def run(self, **kwargs) -> ToolResult:
        username = kwargs.get("username", "").strip()
        if not username:
            return ToolResult(success=False, output="", error="Username is required")

        found: list[str] = []
        not_found: list[str] = []
        errors: list[str] = []

        async def _check(platform: str, url_template: str) -> None:
            url = url_template.format(username=username)
            try:
                async with httpx.AsyncClient(
                    timeout=8, follow_redirects=True, headers=_HEADERS
                ) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        found.append(f"[+] {platform}: {url}")
                    elif resp.status_code == 404:
                        not_found.append(f"[-] {platform}: not found")
                    else:
                        not_found.append(f"[?] {platform}: HTTP {resp.status_code}")
            except Exception:
                errors.append(f"[!] {platform}: connection error")

        tasks = [_check(p, u) for p, u in PLATFORMS.items()]
        await asyncio.gather(*tasks)

        lines = [f"Username search results for: {username}\n"]
        if found:
            lines.append("FOUND:")
            lines.extend(sorted(found))
        if not_found:
            lines.append("\nNOT FOUND / UNCERTAIN:")
            lines.extend(sorted(not_found))
        if errors:
            lines.append("\nERRORS:")
            lines.extend(sorted(errors))

        return ToolResult(success=True, output="\n".join(lines))
