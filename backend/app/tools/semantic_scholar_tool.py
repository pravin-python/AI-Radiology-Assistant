"""
Semantic Scholar search tool for the LangChain agent.

Uses the Semantic Scholar Academic Graph API (free, no key required for
basic endpoints at ≤100 req/5 min).
"""

from __future__ import annotations

import httpx
from langchain_core.tools import BaseTool

from app.utils.logger import get_logger

logger = get_logger(__name__)

_BASE = "https://api.semanticscholar.org/graph/v1"


class SemanticScholarTool(BaseTool):
    """Search Semantic Scholar for academic papers and citations."""

    name: str = "semantic_scholar_search"
    description: str = (
        "Search Semantic Scholar for academic papers. "
        "Use when the user needs scholarly references, citation counts, "
        "or detailed academic information about radiology topics."
    )

    async def _arun(self, query: str) -> str:
        try:
            papers = await self._search(query, limit=5)
            if not papers:
                return "No Semantic Scholar results found."
            return self._format(papers)
        except Exception as exc:
            logger.error("semantic_scholar.search_failed", error=str(exc))
            return f"Semantic Scholar error: {exc}"

    def _run(self, query: str) -> str:
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self._arun(query))

    # ── Internals ──────────────────────────────────────────

    async def _search(self, query: str, limit: int = 5) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{_BASE}/paper/search",
                params={
                    "query": query,
                    "limit": limit,
                    "fields": (
                        "title,authors,year,citationCount,"
                        "externalIds,abstract,journal,url"
                    ),
                },
            )
            resp.raise_for_status()
            data = resp.json().get("data", [])
            papers: list[dict] = []
            for p in data:
                ext = p.get("externalIds") or {}
                papers.append(
                    {
                        "title": p.get("title", ""),
                        "authors": [
                            a.get("name", "") for a in (p.get("authors") or [])
                        ],
                        "year": p.get("year"),
                        "citations": p.get("citationCount", 0),
                        "doi": ext.get("DOI", ""),
                        "pmid": ext.get("PubMed", ""),
                        "url": p.get("url", ""),
                        "abstract": (p.get("abstract") or "")[:300],
                        "journal": (p.get("journal") or {}).get("name", ""),
                    }
                )
            return papers

    @staticmethod
    def _format(papers: list[dict]) -> str:
        parts: list[str] = []
        for i, p in enumerate(papers, 1):
            authors = ", ".join(p["authors"][:3])
            if len(p["authors"]) > 3:
                authors += " et al."
            parts.append(
                f"[{i}] {p['title']}\n"
                f"    Authors: {authors}\n"
                f"    Journal: {p['journal']} ({p['year']})\n"
                f"    Citations: {p['citations']}  DOI: {p['doi']}\n"
                f"    PMID: {p['pmid']}\n"
                f"    {p['abstract']}"
            )
        return "\n\n".join(parts)
