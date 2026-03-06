"""
PubMed search tool for the LangChain agent.

Uses the NCBI E-Utilities API (no key required for ≤3 req/s).
"""

from __future__ import annotations

from typing import Any

import httpx
from langchain_core.tools import BaseTool

from app.utils.logger import get_logger

logger = get_logger(__name__)

_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class PubMedTool(BaseTool):
    """Search PubMed for medical and radiology literature."""

    name: str = "pubmed_search"
    description: str = (
        "Search PubMed for peer-reviewed medical articles. "
        "Use this when the user asks about clinical evidence, "
        "imaging studies, or radiology research. Returns title, "
        "abstract, DOI, and PMID."
    )

    async def _arun(self, query: str) -> str:
        """Async search PubMed and return formatted results."""
        try:
            articles = await self._search(query, max_results=5)
            if not articles:
                return "No PubMed results found for this query."
            return self._format(articles)
        except Exception as exc:
            logger.error("pubmed.search_failed", error=str(exc))
            return f"PubMed search error: {exc}"

    def _run(self, query: str) -> str:
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self._arun(query))

    # ── Internals ──────────────────────────────────────────

    async def _search(self, query: str, max_results: int = 5) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            # Step 1: search for IDs
            search_resp = await client.get(
                f"{_BASE}/esearch.fcgi",
                params={
                    "db": "pubmed",
                    "term": query,
                    "retmax": max_results,
                    "retmode": "json",
                    "sort": "relevance",
                },
            )
            search_resp.raise_for_status()
            ids = search_resp.json()["esearchresult"].get("idlist", [])
            if not ids:
                return []

            # Step 2: fetch summaries
            fetch_resp = await client.get(
                f"{_BASE}/esummary.fcgi",
                params={
                    "db": "pubmed",
                    "id": ",".join(ids),
                    "retmode": "json",
                },
            )
            fetch_resp.raise_for_status()
            result = fetch_resp.json().get("result", {})

            articles: list[dict] = []
            for pmid in ids:
                info = result.get(pmid, {})
                articles.append(
                    {
                        "pmid": pmid,
                        "title": info.get("title", ""),
                        "authors": [
                            a.get("name", "") for a in info.get("authors", [])
                        ],
                        "journal": info.get("fulljournalname", ""),
                        "year": info.get("pubdate", "")[:4],
                        "doi": next(
                            (
                                aid["value"]
                                for aid in info.get("articleids", [])
                                if aid["idtype"] == "doi"
                            ),
                            "",
                        ),
                    }
                )
            return articles

    @staticmethod
    def _format(articles: list[dict]) -> str:
        parts: list[str] = []
        for i, a in enumerate(articles, 1):
            authors = ", ".join(a["authors"][:3])
            if len(a["authors"]) > 3:
                authors += " et al."
            parts.append(
                f"[{i}] {a['title']}\n"
                f"    Authors: {authors}\n"
                f"    Journal: {a['journal']} ({a['year']})\n"
                f"    PMID: {a['pmid']}  DOI: {a['doi']}"
            )
        return "\n\n".join(parts)
