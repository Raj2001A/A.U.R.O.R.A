"""
core/context_builder.py
Latency-aware context assembly with in-memory SQLite fact/directive caching.
- Identity facts cached for 5 minutes
- User directives cached for 5 minutes
- ChromaDB skipped for short/simple chat turns
- Session history capped at 6 turns
"""

import time
import logging
from typing import List, Dict, Optional
from memory.vector_store import VectorStore
from memory.long_term_store import LongTermStore
from memory.db_session import AsyncSessionLocal
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

_CACHE_TTL_SECONDS = 300  # 5 minutes


class ContextBuilder:
    """
    Assembles context from four sources:
    1. User directives / Master Protocols (highest priority, cached)
    2. Long-term SQLite identity facts (cached for 5 min)
    3. ChromaDB semantic memory (skipped for simple queries)
    4. Recent session history (last 6 turns)
    """

    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store
        # TTL caches: {cache_key: (timestamp, data)}
        self._fact_cache: Dict[str, tuple] = {}
        self._directive_cache: Dict[str, tuple] = {}

    async def _get_identity_facts(self, cache_key: str = "default") -> str:
        """Return identity facts, served from cache if still fresh."""
        now = time.monotonic()
        if cache_key in self._fact_cache:
            ts, fact_lines = self._fact_cache[cache_key]
            if now - ts < _CACHE_TTL_SECONDS:
                return fact_lines  # Cache hit — zero DB cost

        # Cache miss — query SQLite
        try:
            async with AsyncSessionLocal() as db:
                lt = LongTermStore(db)
                facts = await lt.get_facts(limit=10)
                if facts:
                    fact_lines = "\n".join(f"- {f.content}" for f in facts)
                else:
                    fact_lines = ""
            self._fact_cache[cache_key] = (now, fact_lines)
            return fact_lines
        except Exception as e:
            logger.warning(f"Could not load identity facts: {e}")
            return ""

    async def _get_user_directives(self, cache_key: str = "default") -> str:
        """Return user directives, served from cache if still fresh."""
        now = time.monotonic()
        if cache_key in self._directive_cache:
            ts, directives_text = self._directive_cache[cache_key]
            if now - ts < _CACHE_TTL_SECONDS:
                return directives_text

        try:
            async with AsyncSessionLocal() as db:
                lt = LongTermStore(db)
                directives = await lt.get_directives()
                if directives:
                    directives_text = "\n".join(
                        f"- [{d.key.upper()}]: {d.value}" for d in directives
                    )
                else:
                    directives_text = ""
            self._directive_cache[cache_key] = (now, directives_text)
            return directives_text
        except Exception as e:
            logger.warning(f"Could not load user directives: {e}")
            return ""

    def _should_skip_semantic(self, intent: str, user_input: str) -> bool:
        skip_intents = {"summarize", "computer_control", "manage_tasks", "manage_notes"}
        if intent in skip_intents:
            return True
        if len(user_input.split()) <= 5:
            return True
        return False

    async def build_context(
        self,
        user_input: str,
        session_history: Optional[List[Dict]] = None,
        intent: str = "chat",
    ) -> str:
        """Assemble full context string for LLM prompt injection."""

        # 1. User directives (highest priority, cached)
        directives_ctx = await self._get_user_directives()

        # 2. Identity facts (cached)
        identity_ctx = await self._get_identity_facts()

        # 3. Semantic memory (conditionally skipped)
        semantic_ctx = ""
        if not self._should_skip_semantic(intent, user_input):
            try:
                docs = self.vector_store.query_similarity(user_input, n_results=2)
                if docs:
                    semantic_ctx = "\n".join(docs)
            except Exception as e:
                logger.warning(f"ChromaDB retrieval skipped: {e}")

        # 4. Session history — last 6 turns only
        session_ctx = ""
        if session_history:
            recent = session_history[-6:]
            session_ctx = "\n".join(
                f"{m['role'].capitalize()}: {m['content']}" for m in recent
            )

        # 5. Assemble — directives first (highest priority)
        parts = []
        if directives_ctx:
            parts.append(f"[Master Protocols]\n{directives_ctx}")
        if identity_ctx:
            parts.append(f"[Known Facts]\n{identity_ctx}")
        if semantic_ctx:
            parts.append(f"[Relevant Memory]\n{semantic_ctx}")
        if session_ctx:
            parts.append(f"[Recent Conversation]\n{session_ctx}")

        return "\n\n".join(parts) if parts else "No prior context."

    def invalidate_fact_cache(self):
        """Call after a memory save to force fresh SQLite read."""
        self._fact_cache.clear()

    def invalidate_directive_cache(self):
        """Call after directive upsert/delete to force fresh read."""
        self._directive_cache.clear()
