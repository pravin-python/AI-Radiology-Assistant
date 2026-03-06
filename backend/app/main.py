"""
FastAPI application entry point.

- Configures CORS, logging, and lifespan events.
- Mounts the API router.
- Initialises the Qdrant collection on startup.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import settings
from app.utils.logger import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup / shutdown hooks."""
    logger.info(
        "app.startup",
        app=settings.app_name,
        env=settings.app_env,
        llm=settings.default_llm_provider,
    )

    # Ensure the Qdrant collection exists.
    from app.rag.vector_store import vector_store

    try:
        await vector_store.ensure_collection()
    except Exception as exc:
        logger.warning("qdrant.init_failed", error=str(exc))

    yield  # ← application is running

    logger.info("app.shutdown")


app = FastAPI(
    title=settings.app_name,
    description=(
        "RAG-based radiology chatbot powered by LangChain agents. "
        "Provides evidence-based answers with verified scientific citations."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ───────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ─────────────────────────────────────────────────
from app.api.routes import router  # noqa: E402

app.include_router(router, prefix="/api")


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs",
    }
