"""
Exa.ai research search tool for the LangChain agent.

Provides research-grade search results via the Exa API.
"""

from __future__ import annotations

import httpx
from langchain_core.tools import BaseTool

from app.config.settings import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ExaSearchTool(BaseTool):
    """Research-grade search using Exa.ai."""

    name: str = "exa_search"
    description: str = (
        "Research-grade search via Exa.ai. Use for deep research queries "
        "about radiology, medical imaging modalities, or when other tools "
        "do not return sufficient results."
    )

    async def _arun(self, query: str) -> str:
        if not settings.exa_api_key:
            return "Exa API key not configured."
        try:
            results = await self._search(query)
            if not results:
                return "No Exa results found."
            return self._format(results)
        except Exception as exc:
            logger.error("exa.search_failed", error=str(exc))
            return f"Exa search error: {exc}"

    def _run(self, query: str) -> str:
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self._arun(query))

    # ── Internals ──────────────────────────────────────────

    async def _search(self, query: str) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                "https://api.exa.ai/search",
                headers={"x-api-key": settings.exa_api_key},
                json={
                    "query": query,
                    "num_results": 5,
                    "use_autoprompt": True,
                    "type": "auto",
                    "contents": {"text": {"max_characters": 500}},
                },
            )
            resp.raise_for_status()
            return resp.json().get("results", [])

    @staticmethod
    def _format(results: list[dict]) -> str:
        parts: list[str] = []
        for i, r in enumerate(results, 1):
            text = r.get("text", "")[:400]
            parts.append(
                f"[{i}] {r.get('title', 'Untitled')}\n"
                f"    URL: {r.get('url', '')}\n"
                f"    {text}"
            )
        return "\n\n".join(parts)
