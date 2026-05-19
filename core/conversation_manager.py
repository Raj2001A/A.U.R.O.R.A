from llm.ollama_client import OllamaClient
from core.intent_classifier import IntentClassifier
from core.context_builder import ContextBuilder
from core.response_validator import ResponseValidator
from core.prompts import build_system_prompt
from memory.vector_store import VectorStore
from memory.manager import MemoryManager
from logs.logger import logger
from typing import Dict, List, AsyncGenerator
import os

class ConversationManager:
    """
    Central orchestrator for A.U.R.O.R.A conversations.
    
    Responsibilities are delegated to:
    - ContextBuilder: Assembles context from memory
    - IntentClassifier: Determines user intent
    - ResponseValidator: Validates LLM output
    - MemoryManager: Handles memory proposals and confirmations
    """
    
    def __init__(self):
        if os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY"):
            from llm.cloud_client import CloudLLMClient
            self.llm = CloudLLMClient()
            logger.info("Using CloudLLMClient for inference.")
        else:
            self.llm = OllamaClient()
            logger.info("Using local OllamaClient for inference.")
            
        self.vector_store = VectorStore()
        # IntentClassifier no longer needs the LLM — uses sentence-transformers internally
        self.intent_classifier = IntentClassifier()
        self.context_builder = ContextBuilder(self.vector_store)
        self.response_validator = ResponseValidator()
        self.memory_manager = MemoryManager(self.vector_store)
        
        # Session histories (in-memory for now)
        self._sessions: Dict[str, List[Dict]] = {}
    
    def _get_session(self, session_id: str) -> List[Dict]:
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        return self._sessions[session_id]

    def get_sessions(self) -> List[Dict]:
        """Return a summary of all active sessions."""
        sessions = []
        for sid, history in self._sessions.items():
            if not history:
                continue
            # preview the first user message
            user_msg = next((m["content"] for m in history if m["role"] == "user"), "Empty Session")
            sessions.append({
                "session_id": sid,
                "preview": user_msg[:50] + "..." if len(user_msg) > 50 else user_msg,
                "msg_count": len(history)
            })
        return sessions

    def delete_session(self, session_id: str) -> bool:
        """Delete a specific session. Returns True if it existed."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            logger.info(f"Session deleted: {session_id}")
            return True
        return False

    def clear_all_sessions(self) -> int:
        """Delete all sessions. Returns count of sessions cleared."""
        count = len(self._sessions)
        self._sessions.clear()
        logger.info(f"All sessions cleared: {count} sessions purged")
        return count

    def _handle_llm_error(self, e: Exception) -> str:
        """Context-aware error messages instead of generic 'trouble thinking'."""
        error_msg = str(e).lower()
        if "not found" in error_msg:
            return "My brain model isn't loaded. Please run: ollama create aurora -f Modelfile"
        elif "connection" in error_msg or "refused" in error_msg:
            return "I can't reach my thinking engine. Is Ollama running?"
        elif "timeout" in error_msg:
            return "That took too long. Could you try a simpler question?"
        else:
            logger.error(f"LLM generation failed: {e}")
            return "Something went wrong on my end. Please try again."

    async def _prepare_context(self, user_input: str, session: List[Dict], session_id: str):
        """Shared context preparation for both streaming and non-streaming paths."""
        from core.prompts import build_system_prompt
        
        # ── ZERO-LATENCY BYPASS FOR SLMS ──────────────────────────────────────
        model_name = self.llm.model.lower()
        if "personaplex" in model_name or "0.5b" in model_name or "1b" in model_name:
            # Skip massive 20+ second hit of loading the intent embedding model
            # Skip DB vector lookups. Just use short-term conversation history.
            return "chat", build_system_prompt("chat", ""), session[-6:], None

        # Intent classification
        intent = await self.intent_classifier.classify(user_input)
        logger.info(f"Classified intent: {intent}")

        # Tool execution
        from tools.manager import get_tool_manager
        tool_result = await get_tool_manager().execute_tool(intent, user_input)
        tool_context = ""
        if tool_result:
            logger.info(f"Tool executed. Result: {tool_result}")
            tool_context = f"\n[SYSTEM TOOL OUTPUT]\n{tool_result}\n"

        # Build context
        context = await self.context_builder.build_context(user_input, session, intent=intent)
        if tool_context:
            context += tool_context

        # Build system prompt
        system_prompt = build_system_prompt(intent, context)
        return intent, system_prompt, session[-6:], None

    async def _post_process(self, user_input: str, response: str, intent: str,
                            user_id: int, session_id: str, session: List[Dict]) -> str:
        """Shared post-processing: validate, log, store memory. Returns sanitized response."""
        _, sanitized = self.response_validator.validate(response, intent)

        session.append({"role": "user", "content": user_input})
        session.append({"role": "assistant", "content": sanitized})

        from core.interaction_logger import get_interaction_logger
        await get_interaction_logger().log_interaction(
            user_id=user_id,
            session_id=session_id,
            user_input=user_input,
            assistant_response=sanitized,
            metadata={"intent": intent, "model": self.llm.model}
        )

        self.vector_store.add_memory(
            text=f"User asked: {user_input[:100]}",
            metadata={"user_id": user_id, "type": "conversation_snippet"}
        )

        # Auto-compact session if it's getting too long
        try:
            from core.context_compactor import compact_session
            await compact_session(session, self.llm, self.vector_store, session_id)
        except Exception as e:
            logger.warning(f"Context compaction skipped: {e}")

        return sanitized

    async def process_input(self, user_input: str, user_id: int, session_id: str = "default") -> str:
        logger.info(f"Processing input from user {user_id}: {user_input}")
        session = self._get_session(session_id)

        intent, system_prompt, history, early_return = await self._prepare_context(
            user_input, session, session_id
        )
        if early_return:
            return early_return

        try:
            response = await self.llm.generate(
                prompt=user_input,
                system_prompt=system_prompt,
                history=history
            )
        except Exception as e:
            return self._handle_llm_error(e)

        # _post_process now returns the sanitized response — no duplicate validate() call
        sanitized = await self._post_process(user_input, response, intent, user_id, session_id, session)
        return sanitized

    async def process_input_stream(self, user_input: str, user_id: int,
                                    session_id: str = "default") -> AsyncGenerator[str, None]:
        """Streaming version — yields tokens as they arrive from the LLM.
        After the first pass, checks for OpenClaw tool calls and runs a second pass if needed."""
        logger.info(f"Streaming input from user {user_id}: {user_input}")
        session = self._get_session(session_id)

        intent, system_prompt, history, early_return = await self._prepare_context(
            user_input, session, session_id
        )
        if early_return:
            yield early_return
            return

        # ── Pass 1: Normal LLM streaming ─────────────────────────────────
        full_response = ""
        try:
            async for token in self.llm.generate_stream(
                prompt=user_input,
                system_prompt=system_prompt,
                history=history
            ):
                full_response += token
                yield token
        except Exception as e:
            yield self._handle_llm_error(e)
            return

        # Post-processing after stream completes
        await self._post_process(user_input, full_response, intent, user_id, session_id, session)

# Singleton instance
conversation_manager = ConversationManager()

