"""
Qdrant vector store wrapper.

Handles collection creation, document upsert, and similarity search
with metadata filtering.
"""

from __future__ import annotations

from uuid import uuid4

from qdrant_client import AsyncQdrantClient, models

from app.config.settings import settings
from app.rag.embeddings import embed_text, embed_texts
from app.utils.logger import get_logger

logger = get_logger(__name__)


class QdrantVectorStore:
    """Async wrapper around the Qdrant vector database."""

    def __init__(self) -> None:
        self.client = AsyncQdrantClient(
            host=settings.qdrant_host,
            port=settings.qdrant_port,
        )
        self.collection = settings.qdrant_collection
        self.dimension = settings.embedding_dimension

    # ── Lifecycle ──────────────────────────────────────────

    async def ensure_collection(self) -> None:
        """Create the collection if it does not exist."""
        collections = await self.client.get_collections()
        names = [c.name for c in collections.collections]
        if self.collection not in names:
            await self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=self.dimension,
                    distance=models.Distance.COSINE,
                ),
            )
            logger.info(
                "qdrant.collection_created",
                collection=self.collection,
            )
        else:
            logger.info("qdrant.collection_exists", collection=self.collection)

    async def health_check(self) -> bool:
        """Return True if Qdrant is reachable."""
        try:
            await self.client.get_collections()
            return True
        except Exception:
            return False

    # ── Upsert ─────────────────────────────────────────────

    async def upsert_documents(
        self,
        texts: list[str],
        metadatas: list[dict] | None = None,
    ) -> list[str]:
        """Embed and store documents. Returns the generated point IDs."""
        vectors = await embed_texts(texts)
        metadatas = metadatas or [{}] * len(texts)
        ids: list[str] = []

        points: list[models.PointStruct] = []
        for text, vec, meta in zip(texts, vectors, metadatas):
            point_id = uuid4().hex
            ids.append(point_id)
            payload = {
                "text": text,
                "source": meta.get("source", ""),
                "publication": meta.get("publication", ""),
                **meta,
            }
            points.append(
                models.PointStruct(id=point_id, vector=vec, payload=payload)
            )

        await self.client.upsert(
            collection_name=self.collection,
            points=points,
        )
        logger.info("qdrant.upserted", count=len(points))
        return ids

    # ── Search ─────────────────────────────────────────────

    async def similarity_search(
        self,
        query: str,
        top_k: int = 5,
        score_threshold: float = 0.5,
    ) -> list[dict]:
        """Return the top-k most similar documents to *query*."""
        query_vector = await embed_text(query)

        results = await self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            limit=top_k,
            score_threshold=score_threshold,
        )

        documents: list[dict] = []
        for hit in results.points:
            documents.append(
                {
                    "id": hit.id,
                    "text": hit.payload.get("text", ""),
                    "score": hit.score,
                    "source": hit.payload.get("source", ""),
                    "publication": hit.payload.get("publication", ""),
                    "metadata": hit.payload,
                }
            )
        return documents


# Module-level singleton.
vector_store = QdrantVectorStore()
