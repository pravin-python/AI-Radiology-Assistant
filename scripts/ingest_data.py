"""
Document ingestion CLI script.

Usage:
    python scripts/ingest_data.py --file path/to/document.pdf
    python scripts/ingest_data.py --dir path/to/docs/
    python scripts/ingest_data.py --text "Inline text to ingest" --source "Manual"
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Add project root to path so imports work.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.rag.vector_store import vector_store  # noqa: E402
from app.utils.logger import get_logger, setup_logging  # noqa: E402

setup_logging()
logger = get_logger("ingest")


def _extract_text_from_pdf(path: Path) -> str:
    """Extract text from a PDF file."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return "\n\n".join(
            page.extract_text() or "" for page in reader.pages
        )
    except ImportError:
        logger.error("pypdf not installed — run: pip install pypdf")
        sys.exit(1)


def _extract_text(path: Path) -> str:
    """Read text from .txt, .md, or .pdf files."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_text_from_pdf(path)
    return path.read_text(encoding="utf-8")


def _chunk_text(text: str, max_chunk: int = 800, overlap: int = 100) -> list[str]:
    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) > max_chunk and current:
            chunks.append(current.strip())
            current = current[-overlap:] + "\n\n" + para
        else:
            current = (current + "\n\n" + para) if current else para
    if current.strip():
        chunks.append(current.strip())
    return chunks or [text]


async def ingest_file(path: Path, source: str = "") -> int:
    """Ingest a single file into Qdrant. Returns chunk count."""
    text = _extract_text(path)
    if not text.strip():
        logger.warning("ingest.empty_file", path=str(path))
        return 0

    chunks = _chunk_text(text)
    metadatas = [{"source": source or str(path), "publication": path.stem}] * len(chunks)
    await vector_store.ensure_collection()
    ids = await vector_store.upsert_documents(chunks, metadatas)
    logger.info("ingest.file_done", path=str(path), chunks=len(ids))
    return len(ids)


async def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest documents into Qdrant.")
    parser.add_argument("--file", type=str, help="Path to a single document.")
    parser.add_argument("--dir", type=str, help="Path to a directory of documents.")
    parser.add_argument("--text", type=str, help="Inline text to ingest.")
    parser.add_argument("--source", type=str, default="", help="Source label.")
    args = parser.parse_args()

    total = 0

    if args.text:
        chunks = _chunk_text(args.text)
        metadatas = [{"source": args.source or "inline"}] * len(chunks)
        await vector_store.ensure_collection()
        ids = await vector_store.upsert_documents(chunks, metadatas)
        total += len(ids)

    if args.file:
        total += await ingest_file(Path(args.file), args.source)

    if args.dir:
        dirpath = Path(args.dir)
        for f in sorted(dirpath.glob("**/*")):
            if f.suffix.lower() in (".txt", ".md", ".pdf"):
                total += await ingest_file(f, args.source)

    print(f"\n✅ Ingested {total} chunks into Qdrant.")


if __name__ == "__main__":
    asyncio.run(main())
