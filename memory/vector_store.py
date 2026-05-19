"""
memory/vector_store.py
ChromaDB-backed semantic memory with graceful fallback.
If ChromaDB fails to initialize (e.g., Pydantic v1 incompatibility),
falls back to a simple in-memory keyword-based store so the app still works.
"""

import uuid
import logging
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)


class VectorStore:
    def __init__(self):
        self._use_fallback = False
        self._fallback_store = []  # list of {"id": str, "text": str, "metadata": dict}

        try:
            import chromadb
            self.client = chromadb.PersistentClient(path=settings.VECTOR_DB_PATH)
            self.collection = self.client.get_or_create_collection(name="aurora_memory")
            logger.info("ChromaDB vector store initialized successfully.")
        except Exception as e:
            logger.warning(f"ChromaDB unavailable ({e}). Using in-memory fallback.")
            self._use_fallback = True
            self.client = None
            self.collection = None

    def add_memory(self, text: str, metadata: dict = None):
        if metadata is None:
            metadata = {}

        if self._use_fallback:
            self._fallback_store.append({
                "id": str(uuid.uuid4()),
                "text": text,
                "metadata": metadata,
            })
            # Keep fallback store bounded
            if len(self._fallback_store) > 500:
                self._fallback_store = self._fallback_store[-500:]
            return

        try:
            self.collection.add(
                documents=[text],
                metadatas=[metadata],
                ids=[str(uuid.uuid4())]
            )
        except Exception as e:
            logger.warning(f"ChromaDB add_memory failed: {e}")

    def query_similarity(self, text: str, n_results: int = 3):
        if self._use_fallback:
            # Simple keyword overlap fallback
            query_words = set(text.lower().split())
            scored = []
            for item in self._fallback_store:
                doc_words = set(item["text"].lower().split())
                overlap = len(query_words & doc_words)
                if overlap > 0:
                    scored.append((overlap, item["text"]))
            scored.sort(key=lambda x: x[0], reverse=True)
            return [s[1] for s in scored[:n_results]]

        try:
            results = self.collection.query(
                query_texts=[text],
                n_results=n_results
            )
            return results["documents"][0] if results["documents"] else []
        except Exception as e:
            logger.warning(f"ChromaDB query failed: {e}")
            return []
