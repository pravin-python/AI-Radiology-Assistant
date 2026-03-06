"""
Embedding service supporting Cohere and OpenAI providers.

Provides async single-text and batch embedding with a simple cache.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from typing import TYPE_CHECKING

from langchain_core.embeddings import Embeddings

from app.config.settings import settings
from app.utils.logger import get_logger

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)

# In-memory LRU cache keyed on text hash (avoids re-embedding identical text).
_CACHE: dict[str, list[float]] = {}
_MAX_CACHE = 2048


def _cache_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def get_embedding_model() -> Embeddings:
    """Return the configured LangChain embedding model."""
    if settings.embedding_provider == "cohere":
        from langchain_cohere import CohereEmbeddings

        return CohereEmbeddings(
            model=settings.embedding_model,
            cohere_api_key=settings.cohere_api_key,
        )

    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        model=settings.embedding_model,
        openai_api_key=settings.openai_api_key,
    )


@lru_cache(maxsize=1)
def _model() -> Embeddings:
    """Singleton embedding model."""
    return get_embedding_model()


async def embed_text(text: str) -> list[float]:
    """Embed a single text string, returning the vector."""
    key = _cache_key(text)
    if key in _CACHE:
        return _CACHE[key]

    model = _model()
    vector = await model.aembed_query(text)

    if len(_CACHE) < _MAX_CACHE:
        _CACHE[key] = vector
    return vector


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts. Cached entries are reused."""
    uncached_indices: list[int] = []
    uncached_texts: list[str] = []
    results: list[list[float] | None] = [None] * len(texts)

    for i, t in enumerate(texts):
        key = _cache_key(t)
        if key in _CACHE:
            results[i] = _CACHE[key]
        else:
            uncached_indices.append(i)
            uncached_texts.append(t)

    if uncached_texts:
        model = _model()
        vectors = await model.aembed_documents(uncached_texts)
        for idx, vec in zip(uncached_indices, vectors):
            results[idx] = vec
            key = _cache_key(texts[idx])
            if len(_CACHE) < _MAX_CACHE:
                _CACHE[key] = vec

    return results  # type: ignore[return-value]
