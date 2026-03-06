"""
Pydantic models defining the API request / response contract.

Every model uses ``model_config = ConfigDict(from_attributes=True)`` so
ORM-style objects can be serialized directly.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


# ── Enums ──────────────────────────────────────────────────


class MessageRole(str, Enum):
    """Chat message sender."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class SourceType(str, Enum):
    """Origin of a retrieved document / citation."""

    VECTOR_DB = "vector_db"
    PUBMED = "pubmed"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    TAVILY = "tavily"
    EXA = "exa"


# ── Citations & Sources ───────────────────────────────────


class Citation(BaseModel):
    """A single verified scientific citation."""

    model_config = ConfigDict(from_attributes=True)

    title: str
    authors: list[str] = Field(default_factory=list)
    journal: str = ""
    year: int | None = None
    doi: str = ""
    pmid: str = ""
    url: str = ""
    abstract: str = ""
    verified: bool = False


class Source(BaseModel):
    """A retrieval source that contributed to the answer."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    source_type: SourceType
    title: str = ""
    content: str = ""
    url: str = ""
    score: float = 0.0
    metadata: dict = Field(default_factory=dict)


# ── Chat ───────────────────────────────────────────────────


class ChatMessage(BaseModel):
    """A single message in the conversation history."""

    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ChatRequest(BaseModel):
    """Incoming chat request from the frontend."""

    query: str = Field(..., min_length=1, max_length=2000)
    conversation_id: UUID = Field(default_factory=uuid4)
    history: list[ChatMessage] = Field(default_factory=list)
    stream: bool = True


class ChatResponse(BaseModel):
    """Full response returned after LLM generation + citation verification."""

    model_config = ConfigDict(from_attributes=True)

    conversation_id: UUID
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    model_used: str = ""
    latency_ms: float = 0.0


class StreamChunk(BaseModel):
    """A single SSE chunk during streaming responses."""

    event: str = "token"  # token | sources | citations | done | error
    data: str = ""


# ── Ingest ─────────────────────────────────────────────────


class IngestRequest(BaseModel):
    """Request to ingest a document into the vector store."""

    text: str = Field(..., min_length=1)
    source: str = ""
    publication: str = ""
    metadata: dict = Field(default_factory=dict)


class IngestResponse(BaseModel):
    """Result of an ingest operation."""

    document_id: str
    chunks_stored: int
    collection: str


# ── Health ─────────────────────────────────────────────────


class HealthResponse(BaseModel):
    """Health-check payload."""

    status: str = "healthy"
    version: str = "1.0.0"
    qdrant_connected: bool = False
    llm_provider: str = ""
