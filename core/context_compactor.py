"""
core/context_compactor.py
Rolling context window with auto-summarization.

When a session exceeds MAX_TURNS, the oldest turns are summarized
by the LLM into a compact paragraph and stored in ChromaDB.
The in-memory session is then trimmed to the most recent turns.

Design constraints (16GB RAM, 2048 context tokens):
- Uses the same local 7B model for summarization (no external API)
- Single-shot summary prompt kept under 500 tokens
- Stores summaries in ChromaDB for future semantic retrieval
- Compaction runs asynchronously after each response
"""

import logging
from typing import List, Dict
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

# Trigger compaction when session exceeds this many messages
MAX_TURNS = 10
# How many of the oldest messages to summarize at once
SUMMARIZE_BATCH = 6
# Keep this many recent messages after compaction
KEEP_RECENT = 4

# Lightweight summarization prompt — kept minimal to save tokens
_SUMMARIZE_PROMPT = (
    "Summarize the following conversation in 2-3 sentences. "
    "Focus on the key topics discussed, any decisions made, and important facts mentioned. "
    "Be concise.\n\n"
)


async def compact_session(
    session: List[Dict],
    llm,
    vector_store,
    session_id: str = "default",
) -> List[Dict]:
    """
    If the session is too long, summarize the oldest turns and store
    the summary in ChromaDB. Returns the (possibly trimmed) session.
    
    This mutates the session list in-place AND returns it.
    """
    if len(session) <= MAX_TURNS:
        return session  # No compaction needed

    logger.info(
        f"Context compaction triggered for session '{session_id}': "
        f"{len(session)} turns > {MAX_TURNS} limit"
    )

    # Extract the oldest turns to summarize
    old_turns = session[:SUMMARIZE_BATCH]
    
    # Build a conversation transcript for the summarizer
    transcript_lines = []
    for msg in old_turns:
        role = msg.get("role", "unknown").capitalize()
        content = msg.get("content", "")[:200]  # Truncate long messages
        transcript_lines.append(f"{role}: {content}")
    
    transcript = "\n".join(transcript_lines)
    summary_prompt = _SUMMARIZE_PROMPT + transcript

    # Generate summary using the same local LLM
    try:
        summary = await llm.generate(
            prompt=summary_prompt,
            system_prompt="You are a concise summarizer. Output only the summary, nothing else.",
        )
        summary = summary.strip()
        
        if not summary or len(summary) < 10:
            logger.warning("Compaction summary was too short, skipping")
            return session

        logger.info(
            f"Compaction summary generated: {len(summary)} chars "
            f"(compressed {SUMMARIZE_BATCH} turns)"
        )

        # Store the summary in ChromaDB for future retrieval
        vector_store.add_memory(
            text=f"[Session Summary] {summary}",
            metadata={
                "type": "session_summary",
                "session_id": session_id,
                "turns_summarized": SUMMARIZE_BATCH,
            },
        )

        # Trim the session: remove summarized turns, keep recent ones
        remaining = session[SUMMARIZE_BATCH:]
        session.clear()
        session.extend(remaining)

        logger.info(
            f"Session compacted: {SUMMARIZE_BATCH} turns summarized, "
            f"{len(session)} turns remaining"
        )

    except Exception as e:
        logger.error(f"Context compaction failed: {e}")
        # Don't crash — just skip compaction this round

    return session
