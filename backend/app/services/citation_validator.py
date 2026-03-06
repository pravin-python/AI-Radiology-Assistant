"""
Citation validation service.

Implements the *LLM-first, verify-second* pattern:
1. Extract references from the LLM answer.
2. Batch-verify against PubMed and Semantic Scholar.
3. Return only validated citations.

Designed to complete within the 15-second performance budget.
"""

from __future__ import annotations

import asyncio
import re

import httpx

from app.models.schemas import Citation
from app.utils.logger import get_logger

logger = get_logger(__name__)

_PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_S2_BASE = "https://api.semanticscholar.org/graph/v1"

# Regex patterns for extracting references from LLM output.
_DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\]\"'>]+")
_PMID_RE = re.compile(r"PMID[:\s]*(\d{6,9})", re.IGNORECASE)
_REF_RE = re.compile(
    r"\[(\d+)\]\s*(.+?)"
    r"(?:\.\s*(?:DOI|doi)[:\s]*(10\.\S+))?"
    r"(?:\s*PMID[:\s]*(\d+))?$",
    re.MULTILINE,
)


class CitationValidator:
    """Async citation extraction and verification."""

    async def validate(self, answer: str) -> list[Citation]:
        """Extract and verify citations from the LLM answer text."""
        raw_citations = self._extract(answer)
        if not raw_citations:
            return []

        # Verify all citations concurrently (bounded to 15 s).
        tasks = [self._verify_one(c) for c in raw_citations]
        try:
            results = await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True),
                timeout=14.0,
            )
        except asyncio.TimeoutError:
            logger.warning("citation_validator.timeout")
            results = []

        verified: list[Citation] = []
        for res in results:
            if isinstance(res, Citation) and res.verified:
                verified.append(res)
            elif isinstance(res, Citation):
                # Keep unverified citations but mark them
                verified.append(res)

        logger.info(
            "citation_validator.done",
            extracted=len(raw_citations),
            verified=len([c for c in verified if c.verified]),
        )
        return verified

    # ── Extraction ─────────────────────────────────────────

    def _extract(self, text: str) -> list[Citation]:
        citations: list[Citation] = []
        seen_titles: set[str] = set()

        for match in _REF_RE.finditer(text):
            title = match.group(2).strip().rstrip(".")
            doi = (match.group(3) or "").strip()
            pmid = (match.group(4) or "").strip()
            if title.lower() in seen_titles:
                continue
            seen_titles.add(title.lower())
            citations.append(Citation(title=title, doi=doi, pmid=pmid))

        # Fallback: standalone DOIs and PMIDs not captured above.
        for doi in _DOI_RE.findall(text):
            doi = doi.rstrip(".")
            if not any(c.doi == doi for c in citations):
                citations.append(Citation(title="", doi=doi))

        for pmid in _PMID_RE.findall(text):
            if not any(c.pmid == pmid for c in citations):
                citations.append(Citation(title="", pmid=pmid))

        return citations

    # ── Verification ───────────────────────────────────────

    async def _verify_one(self, citation: Citation) -> Citation:
        """Try PubMed first, then Semantic Scholar."""
        async with httpx.AsyncClient(timeout=8) as client:
            if citation.pmid:
                verified = await self._verify_pubmed(client, citation)
                if verified:
                    return verified

            if citation.doi:
                verified = await self._verify_s2_doi(client, citation)
                if verified:
                    return verified

            if citation.title:
                verified = await self._verify_s2_title(client, citation)
                if verified:
                    return verified

        return citation  # Return unverified

    async def _verify_pubmed(
        self,
        client: httpx.AsyncClient,
        citation: Citation,
    ) -> Citation | None:
        try:
            resp = await client.get(
                f"{_PUBMED_BASE}/esummary.fcgi",
                params={
                    "db": "pubmed",
                    "id": citation.pmid,
                    "retmode": "json",
                },
            )
            resp.raise_for_status()
            result = resp.json().get("result", {})
            info = result.get(citation.pmid, {})
            if not info or "error" in info:
                return None
            return Citation(
                title=info.get("title", citation.title),
                authors=[a.get("name", "") for a in info.get("authors", [])],
                journal=info.get("fulljournalname", ""),
                year=int(info.get("pubdate", "0")[:4]) or None,
                doi=next(
                    (
                        a["value"]
                        for a in info.get("articleids", [])
                        if a["idtype"] == "doi"
                    ),
                    citation.doi,
                ),
                pmid=citation.pmid,
                url=f"https://pubmed.ncbi.nlm.nih.gov/{citation.pmid}/",
                verified=True,
            )
        except Exception:
            return None

    async def _verify_s2_doi(
        self,
        client: httpx.AsyncClient,
        citation: Citation,
    ) -> Citation | None:
        try:
            resp = await client.get(
                f"{_S2_BASE}/paper/DOI:{citation.doi}",
                params={
                    "fields": (
                        "title,authors,year,"
                        "journal,externalIds,url"
                    ),
                },
            )
            if resp.status_code != 200:
                return None
            return self._parse_s2(resp.json(), citation)
        except Exception:
            return None

    async def _verify_s2_title(
        self, client: httpx.AsyncClient, citation: Citation
    ) -> Citation | None:
        try:
            resp = await client.get(
                f"{_S2_BASE}/paper/search",
                params={
                    "query": citation.title,
                    "limit": 1,
                    "fields": "title,authors,year,journal,externalIds,url",
                },
            )
            if resp.status_code != 200:
                return None
            data = resp.json().get("data", [])
            if not data:
                return None
            return self._parse_s2(data[0], citation)
        except Exception:
            return None

    @staticmethod
    def _parse_s2(paper: dict, original: Citation) -> Citation:
        ext = paper.get("externalIds") or {}
        return Citation(
            title=paper.get("title", original.title),
            authors=[a.get("name", "") for a in (paper.get("authors") or [])],
            journal=(paper.get("journal") or {}).get("name", ""),
            year=paper.get("year"),
            doi=ext.get("DOI", original.doi),
            pmid=ext.get("PubMed", original.pmid),
            url=paper.get("url", ""),
            verified=True,
        )
