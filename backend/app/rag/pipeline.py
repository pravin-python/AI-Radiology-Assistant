"""
RAG pipeline orchestrator.

Coordinates the full retrieval → context assembly → LLM generation flow.
Designed to be called by the LangChain agent *or* directly from the API.
"""

from __future__ import annotations

import time
from typing import AsyncIterator

from langchain_core.documents import Document

from app.config.settings import settings
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    Source,
    SourceType,
    StreamChunk,
)
from app.rag.retriever import RadiologyRetriever
from app.services.citation_validator import CitationValidator
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Prompt template ────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an expert AI radiology assistant. Answer the user's question using
ONLY the provided context. If the context does not contain enough information,
say so clearly.

Rules:
1. Be precise and evidence-based.
2. Cite sources using [1], [2], etc.
3. At the end of your answer, list all references in order.
4. Include DOI / PMID when available.
5. Never fabricate citations.

Context:
{context}
"""


def _get_llm():
    """Return the configured LangChain chat model."""
    provider = settings.default_llm_provider

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model="claude-sonnet-4-20250514",
            anthropic_api_key=settings.anthropic_api_key,
            temperature=0.2,
            max_tokens=4096,
        )
    elif provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=settings.google_api_key,
            temperature=0.2,
            max_output_tokens=4096,
        )
    else:  # groq
        from langchain_groq import ChatGroq

        return ChatGroq(
            model="llama-3.3-70b-versatile",
            groq_api_key=settings.groq_api_key,
            temperature=0.2,
            max_tokens=4096,
        )


class RAGPipeline:
    """Full retrieval-augmented generation pipeline."""

    def __init__(self) -> None:
        self.retriever = RadiologyRetriever()
        self.citation_validator = CitationValidator()

    # ── Helpers ────────────────────────────────────────────

    @staticmethod
    def _docs_to_context(docs: list[Document]) -> str:
        parts: list[str] = []
        for i, doc in enumerate(docs, 1):
            source = doc.metadata.get("source", "unknown")
            parts.append(f"[{i}] (source: {source})\n{doc.page_content}")
        return "\n\n".join(parts)

    @staticmethod
    def _docs_to_sources(docs: list[Document]) -> list[Source]:
        return [
            Source(
                source_type=SourceType.VECTOR_DB,
                title=doc.metadata.get("publication", ""),
                content=doc.page_content[:500],
                url=doc.metadata.get("source", ""),
                score=doc.metadata.get("score", 0.0),
                metadata=doc.metadata,
            )
            for doc in docs
        ]

    # ── Main flow ──────────────────────────────────────────

    async def run(self, request: ChatRequest) -> ChatResponse:
        """Execute the full RAG pipeline (non-streaming)."""
        t0 = time.perf_counter()

        # 1. Retrieve
        docs = await self.retriever.ainvoke(request.query)
        context = self._docs_to_context(docs)
        sources = self._docs_to_sources(docs)

        # 2. Build messages
        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [
            SystemMessage(content=SYSTEM_PROMPT.format(context=context)),
            HumanMessage(content=request.query),
        ]

        # 3. Generate
        llm = _get_llm()
        response = await llm.ainvoke(messages)
        answer = response.content

        # 4. Validate citations
        citations = await self.citation_validator.validate(answer)

        latency = (time.perf_counter() - t0) * 1000

        return ChatResponse(
            conversation_id=request.conversation_id,
            answer=answer,
            citations=citations,
            sources=sources,
            model_used=settings.default_llm_provider,
            latency_ms=round(latency, 1),
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """Execute the RAG pipeline with streaming token output."""
        # 1. Retrieve
        docs = await self.retriever.ainvoke(request.query)
        context = self._docs_to_context(docs)
        sources = self._docs_to_sources(docs)

        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [
            SystemMessage(content=SYSTEM_PROMPT.format(context=context)),
            HumanMessage(content=request.query),
        ]

        # 2. Stream tokens
        llm = _get_llm()
        full_answer = ""
        async for chunk in llm.astream(messages):
            token = chunk.content
            if token:
                full_answer += token
                yield StreamChunk(event="token", data=token)

        # 3. Send sources
        import json

        yield StreamChunk(
            event="sources",
            data=json.dumps([s.model_dump() for s in sources]),
        )

        # 4. Validate and send citations
        citations = await self.citation_validator.validate(full_answer)
        yield StreamChunk(
            event="citations",
            data=json.dumps([c.model_dump() for c in citations]),
        )

        yield StreamChunk(event="done", data="")
