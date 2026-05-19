from llm.ollama_client import OllamaClient
from logs.logger import logger

class ConversationSummarizer:
    """Summarizes old conversation segments to keep context windows manageable."""

    def __init__(self):
        self.llm = OllamaClient()

    async def summarize_session(self, messages: list) -> str:
        """Compress a list of conversation messages into a short summary."""
        conversation = "\n".join(
            [f"{m['role']}: {m['content']}" for m in messages]
        )
        try:
            return await self.llm.generate(
                prompt=f"Summarize this conversation in 2-3 sentences:\n\n{conversation}",
                system_prompt="You are a conversation summarizer. Be concise and factual."
            )
        except Exception as e:
            logger.warning(f"Summarization failed: {e}")
            return "Previous conversation context unavailable."

    async def maybe_compress_session(self, session: list, max_messages: int = 20) -> list:
        """If session exceeds max_messages, compress the oldest half into a summary."""
        if len(session) <= max_messages:
            return session

        # Split: oldest half → summarize, keep newest half
        midpoint = len(session) // 2
        old_messages = session[:midpoint]
        recent_messages = session[midpoint:]

        summary = await self.summarize_session(old_messages)
        logger.info(f"Compressed {len(old_messages)} messages into summary")

        # Inject summary as a system message at the start
        compressed = [{"role": "system", "content": f"[Previous conversation summary: {summary}]"}]
        compressed.extend(recent_messages)
        return compressed
