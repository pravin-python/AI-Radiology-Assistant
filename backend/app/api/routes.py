"""
FastAPI route definitions.

Endpoints:
  POST /chat     — Send a query and receive an AI response (SSE streaming).
  POST /ingest   — Upload medical documents for embedding.
  GET  /health   — Health check.
  GET  /sources  — Return sources used in the last answer (placeholder).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.radiology_agent import RadiologyAgent
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    IngestRequest,
    IngestResponse,
)
from app.rag.vector_store import vector_store
from app.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()

# Singletons initialised at module import.
_agent = RadiologyAgent()


# ── Health ─────────────────────────────────────────────────


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return service health status."""
    from app.config.settings import settings

    qdrant_ok = await vector_store.health_check()
    return HealthResponse(
        status="healthy" if qdrant_ok else "degraded",
        qdrant_connected=qdrant_ok,
        llm_provider=settings.default_llm_provider,
    )


# ── Chat ───────────────────────────────────────────────────


@router.post("/chat")
async def chat(request: ChatRequest):
    """Handle a chat query — returns SSE stream or JSON."""
    logger.info(
        "chat.request",
        query=request.query[:80],
        stream=request.stream,
    )

    if request.stream:
        return StreamingResponse(
            _stream_response(request),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    try:
        response: ChatResponse = await _agent.run(request)
        return response
    except Exception as exc:
        logger.error("chat.error", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


async def _stream_response(request: ChatRequest):
    """Yield Server-Sent Events from the agent stream."""
    try:
        async for chunk in _agent.stream(request):
            data = json.dumps({"event": chunk.event, "data": chunk.data})
            yield f"data: {data}\n\n"
    except Exception as exc:
        logger.error("chat.stream_error", error=str(exc))
        error_data = json.dumps({"event": "error", "data": str(exc)})
        yield f"data: {error_data}\n\n"


# ── Ingest ─────────────────────────────────────────────────


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(request: IngestRequest) -> IngestResponse:
    """Ingest a document into the vector store."""
    logger.info(
        "ingest.start",
        source=request.source,
        text_len=len(request.text),
    )

    try:
        # Simple chunking — split by paragraphs for now.
        chunks = _chunk_text(request.text, max_chunk=800, overlap=100)
        metadatas = [
            {
                "source": request.source,
                "publication": request.publication,
                **request.metadata,
            }
        ] * len(chunks)

        ids = await vector_store.upsert_documents(chunks, metadatas)

        return IngestResponse(
            document_id=ids[0] if ids else "",
            chunks_stored=len(ids),
            collection=vector_store.collection,
        )
    except Exception as exc:
        logger.error("ingest.error", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


# ── Sources (placeholder) ─────────────────────────────────


@router.get("/sources")
async def list_sources():
    """Return available sources / collections metadata."""
    try:
        ok = await vector_store.health_check()
        return {
            "status": "available" if ok else "unavailable",
            "collection": vector_store.collection,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Helpers ────────────────────────────────────────────────


def _chunk_text(
    text: str, max_chunk: int = 800, overlap: int = 100
) -> list[str]:
    """Split text into overlapping chunks by character count."""
    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) > max_chunk and current:
            chunks.append(current.strip())
            # Keep overlap from the end of the previous chunk.
            current = current[-overlap:] + "\n\n" + para
        else:
            current = current + "\n\n" + para if current else para

    if current.strip():
        chunks.append(current.strip())

    return chunks if chunks else [text]
