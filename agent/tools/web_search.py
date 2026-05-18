"""DuckDuckGo web search tool (no API key needed)."""

from __future__ import annotations

from agent.tools.base import BaseTool, ToolResult


class WebSearchTool(BaseTool):
    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return "Search the internet using DuckDuckGo. Returns top results with titles, URLs, and snippets."

    @property
    def parameters_schema(self) -> dict:
        return {
            "query": {"type": "string", "required": True, "description": "Search query"},
            "max_results": {"type": "integer", "required": False, "description": "Number of results (default 5)"},
        }

    async def run(self, **kwargs) -> ToolResult:
        query = kwargs.get("query", "")
        max_results = int(kwargs.get("max_results", 5))

        if not query:
            return ToolResult(success=False, output="", error="Query is required")

        try:
            from duckduckgo_search import DDGS

            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append(
                        f"**{r.get('title', 'No title')}**\n"
                        f"URL: {r.get('href', '')}\n"
                        f"{r.get('body', '')}"
                    )

            if not results:
                return ToolResult(success=True, output="No results found.")

            output = "\n\n---\n\n".join(results)
            return ToolResult(success=True, output=output)

        except ImportError:
            return ToolResult(
                success=False,
                output="",
                error="duckduckgo-search not installed. Run: pip install duckduckgo-search",
            )
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Search error: {exc}")
