"""
Tavily web search tool for the LangChain agent.

Provides medical context from web searches via the Tavily API.
"""

from __future__ import annotations

import httpx
from langchain_core.tools import BaseTool

from app.config.settings import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class TavilySearchTool(BaseTool):
    """Search the web for medical and radiology information via Tavily."""

    name: str = "tavily_search"
    description: str = (
        "Search the web for up-to-date medical and radiology information. "
        "Use when the user needs recent guidelines, clinical protocols, "
        "or general medical context not found in academic databases."
    )

    async def _arun(self, query: str) -> str:
        if not settings.tavily_api_key:
            return "Tavily API key not configured."
        try:
            results = await self._search(query)
            if not results:
                return "No Tavily results found."
            return self._format(results)
        except Exception as exc:
            logger.error("tavily.search_failed", error=str(exc))
            return f"Tavily search error: {exc}"

    def _run(self, query: str) -> str:
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self._arun(query))

    # ── Internals ──────────────────────────────────────────

    async def _search(self, query: str) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": settings.tavily_api_key,
                    "query": f"radiology medical imaging {query}",
                    "search_depth": "advanced",
                    "max_results": 5,
                    "include_answer": False,
                },
            )
            resp.raise_for_status()
            return resp.json().get("results", [])

    @staticmethod
    def _format(results: list[dict]) -> str:
        parts: list[str] = []
        for i, r in enumerate(results, 1):
            content = r.get("content", "")[:400]
            parts.append(
                f"[{i}] {r.get('title', 'Untitled')}\n"
                f"    URL: {r.get('url', '')}\n"
                f"    {content}"
            )
        return "\n\n".join(parts)
