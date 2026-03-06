"""
LangChain-compatible async retriever backed by Qdrant.

Implements ``BaseRetriever`` so it can be plugged directly into any
LangChain chain or agent that expects a retriever.
"""

from __future__ import annotations

from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from app.rag.vector_store import vector_store
from app.utils.logger import get_logger

logger = get_logger(__name__)


class RadiologyRetriever(BaseRetriever):
    """Retrieve radiology documents from the Qdrant vector store."""

    top_k: int = 5
    score_threshold: float = 0.45

    class Config:
        arbitrary_types_allowed = True

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
    ) -> list[Document]:
        """Synchronous fallback — not used in production (prefer async)."""
        import asyncio

        return asyncio.get_event_loop().run_until_complete(
            self._aget_relevant_documents(query, run_manager=run_manager)
        )

    async def _aget_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Any = None,
    ) -> list[Document]:
        """Primary async retrieval path."""
        hits = await vector_store.similarity_search(
            query=query,
            top_k=self.top_k,
            score_threshold=self.score_threshold,
        )

        docs: list[Document] = []
        for hit in hits:
            docs.append(
                Document(
                    page_content=hit["text"],
                    metadata={
                        "id": hit["id"],
                        "score": hit["score"],
                        "source": hit["source"],
                        "publication": hit["publication"],
                    },
                )
            )

        logger.info("retriever.results", query_len=len(query), hits=len(docs))
        return docs
