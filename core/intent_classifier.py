"""
core/intent_classifier.py
Zero-latency intent classification using sentence-transformers cosine similarity.
The LLM is NEVER called for intent classification — eliminates 1-3s of latency on CPU.
"""

import logging
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

# All valid intents the system understands
VALID_INTENTS = {
    "chat", "manage_tasks", "save_memory", "query_identity",
    "search_web", "computer_control", "manage_notes", "summarize"
}

# One representative canonical sentence per intent.
# The classifier embeds the user query and finds the closest match.
INTENT_EXAMPLES = {
    "manage_tasks":    "Remind me to do something, add a task, set a reminder or a todo",
    "save_memory":     "Remember that my favourite colour is blue, save this fact about me",
    "query_identity":  "What do you know about me, who am I, tell me my preferences",
    "search_web":      "Search online for the latest news, look up information, google something",
    "computer_control":"Open the browser, launch an application, close a program, start an app",
    "manage_notes":    "Take a note, save what I said, list my notes, read my notes back",
    "summarize":       "Summarize this text for me, give me a TLDR, sum up the document",
    "chat":            "Hello, how are you, tell me a joke, have a conversation",
}


class IntentClassifier:
    """
    Two-stage classifier:
    Stage 1 — Fast keyword/regex heuristics (microseconds, zero cost)
    Stage 2 — Sentence-transformer cosine similarity (milliseconds, no LLM)

    The LLM is never involved in classification.
    """

    def __init__(self):
        self._embedder = None          # Lazy-loaded on first use
        self._example_embeddings = None

    def _get_embedder(self):
        """Lazy-load sentence-transformers model on first intent fallback."""
        if self._embedder is None:
            try:
                from sentence_transformers import SentenceTransformer
                import numpy as np
                logger.info(f"Loading intent embedder: {settings.INTENT_MODEL}")
                self._embedder = SentenceTransformer(settings.INTENT_MODEL)
                # Pre-compute embeddings for all canonical examples once
                examples = list(INTENT_EXAMPLES.values())
                self._example_embeddings = self._embedder.encode(
                    examples, normalize_embeddings=True, show_progress_bar=False
                )
                self._example_keys = list(INTENT_EXAMPLES.keys())
                logger.info("Intent embedder ready.")
            except Exception as e:
                logger.error(f"Failed to load intent embedder: {e}")
                self._embedder = None
        return self._embedder

    def _classify_by_embedding(self, user_input: str) -> str:
        """Cosine similarity against pre-computed intent embeddings."""
        import numpy as np
        embedder = self._get_embedder()
        if embedder is None:
            return "chat"

        query_embedding = embedder.encode(
            user_input, normalize_embeddings=True, show_progress_bar=False
        )
        similarities = self._example_embeddings @ query_embedding  # dot product = cosine (normalized)
        best_idx = int(np.argmax(similarities))
        best_score = float(similarities[best_idx])
        best_intent = self._example_keys[best_idx]

        logger.info(f"Embedding intent: {best_intent} (score={best_score:.3f})")

        # Only trust the match if similarity is meaningful; otherwise default to chat
        return best_intent if best_score > 0.45 else "chat"

    async def classify(self, user_input: str) -> str:
        """
        Classify user intent.
        Stage 1: Fast heuristics (no compute).
        Stage 2: Embedding similarity (no LLM).
        """
        lower = user_input.lower().strip()

        # ── Stage 1: Heuristic shortcuts ──────────────────────────────────────
        # Task Management
        if any(x in lower for x in ["remind me", "add task", "todo", "set a reminder", "schedule", "new task", "reminder for"]):
            return "manage_tasks"

        # Memory / Facts 
        if any(x in lower for x in ["remember that", "save this", "keep in mind", "don't forget", "i like ", "my favorite", "my preference"]):
            if "what do you" not in lower: # Avoid collisions with query_identity
                return "save_memory"

        # Identity / User Knowledge
        if any(x in lower for x in ["who am i", "my name", "what do you know about me", "my preferences", "identity scan", "core memory"]):
            return "query_identity"

        # Web Search
        if any(x in lower for x in ["search for", "google", "look up", "find info", "search online", "internet search"]):
            return "search_web"

        # OS / Computer Control
        if any(x in lower for x in ["open ", "launch ", "start program", "run app", "close ", "quit ", "exit ", "kill process"]):
            return "computer_control"

        # Notes
        if any(x in lower for x in ["take a note", "save note", "read notes", "list notes", "my notes", "create note"]):
            return "manage_notes"

        # Summarization
        if any(x in lower for x in ["summarize", "summarise", "sum up", "tldr", "brief me", "recap"]):
            return "summarize"

        # ── Stage 2: Embedding semantic similarity (no LLM) ───────────────────
        return self._classify_by_embedding(user_input)
