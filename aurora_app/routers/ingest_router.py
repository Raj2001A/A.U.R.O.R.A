"""
aurora_app/routers/ingest_router.py
Document Ingestion endpoint – Phase 6 RAG Pipeline.

Security guarantees:
  - Extension whitelist (.txt, .md, .pdf only)
  - Filename sanitized via os.path.basename to prevent traversal
  - Files are never written to disk – processed entirely in memory
  - Chunk size deliberately kept small (400 chars) to stay within
    the 7B model's 8192-token context window

Memory profile:
  - PyMuPDF (fitz) loads one page at a time with page.get_text(),
    keeping peak RAM well under 200MB regardless of PDF size.
  - chromadb.add() only stores text strings – no embedding model
    loaded locally (ChromaDB uses its own lightweight default embedder).
"""

import os
import io
import logging
import uuid
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from auth.dependencies import get_current_user
from memory.vector_store import VectorStore

logger = logging.getLogger("aurora")

router = APIRouter(prefix="/memory", tags=["memory"])

# ── Constants ────────────────────────────────────────────────────────────────
_ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}
_CHUNK_SIZE = 400          # characters per chunk
_CHUNK_OVERLAP = 80        # character overlap between chunks
_MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB hard cap per file

# Shared vector store instance (lazy import to avoid circular deps)
_vector_store = None


def _get_vector_store() -> VectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store


# ── Text extraction ──────────────────────────────────────────────────────────

def _extract_text_txt(raw: bytes) -> str:
    """Decode plain text/markdown bytes."""
    return raw.decode("utf-8", errors="replace")


def _extract_text_pdf(raw: bytes) -> str:
    """Extract text from PDF page-by-page using PyMuPDF (low RAM)."""
    try:
        import fitz  # pymupdf
        doc = fitz.open(stream=raw, filetype="pdf")
        pages = []
        for page in doc:
            pages.append(page.get_text())
        doc.close()
        return "\n".join(pages)
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="PDF parsing requires 'pymupdf'. Run: pip install pymupdf"
        )
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"PDF extraction failed: {e}")


def _chunk_text(text: str, source: str) -> List[dict]:
    """
    Split text into overlapping chunks using a simple character-based splitter.
    Returns list of dicts with 'text' and 'metadata'.
    No heavy dependencies – pure Python.
    """
    chunks = []
    start = 0
    chunk_idx = 0

    while start < len(text):
        end = start + _CHUNK_SIZE
        chunk = text[start:end].strip()
        if chunk:
            chunks.append({
                "text": chunk,
                "metadata": {
                    "source": source,
                    "chunk_index": chunk_idx,
                    "type": "document_chunk",
                },
            })
            chunk_idx += 1
        start += _CHUNK_SIZE - _CHUNK_OVERLAP  # slide with overlap

    return chunks


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/ingest")
async def ingest_document(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    """
    Upload a document (PDF, TXT, or MD) and ingest it into ChromaDB.
    The document is chunked and embedded for semantic search via OpenClaw.
    """
    # 1. Security: sanitize filename, check extension
    safe_name = os.path.basename(file.filename or "upload.txt")
    _, ext = os.path.splitext(safe_name)

    if ext.lower() not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(_ALLOWED_EXTENSIONS)}"
        )

    # 2. Read raw bytes (memory-safe: reject oversize files)
    raw = await file.read()
    if len(raw) > _MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(raw) // 1024}KB). Max allowed: 5MB."
        )

    # 3. Extract text based on file type
    if ext.lower() == ".pdf":
        text = _extract_text_pdf(raw)
    else:
        text = _extract_text_txt(raw)

    if not text.strip():
        raise HTTPException(status_code=422, detail="Document appears to be empty or unparseable.")

    # 4. Chunk the text
    chunks = _chunk_text(text, source=safe_name)

    if not chunks:
        raise HTTPException(status_code=422, detail="No chunks could be extracted from document.")

    # 5. Store all chunks in ChromaDB
    vs = _get_vector_store()
    for chunk in chunks:
        vs.add_memory(text=chunk["text"], metadata=chunk["metadata"])

    logger.info(
        f"[Ingest] '{safe_name}' ingested by user {current_user.get('username', '?')}: "
        f"{len(chunks)} chunks stored in ChromaDB."
    )

    return {
        "status": "success",
        "filename": safe_name,
        "chunks_ingested": len(chunks),
        "message": f"'{safe_name}' has been ingested. I can now answer questions about its contents.",
    }
