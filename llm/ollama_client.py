"""
llm/ollama_client.py
Uses ollama.AsyncClient for fully native async I/O.
Eliminates all run_in_executor overhead for dramatically lower latency on CPU.
"""

import ollama
import json
from typing import Optional, List, Dict, AsyncGenerator
from llm.base_llm_client import BaseLLMClient
from config.settings import settings
import logging

logger = logging.getLogger(settings.APP_NAME)


class OllamaClient(BaseLLMClient):
    """
    Async-native Ollama client using ollama.AsyncClient.
    All calls are true coroutines — no thread pool overhead.
    CPU options and LLM parameters are read from runtime_config on every call.
    """

    def __init__(self):
        self.client = ollama.AsyncClient(host=settings.OLLAMA_BASE_URL)

    @property
    def model(self) -> str:
        """Read live model selection from runtime_config."""
        from core.runtime_config import runtime_config
        return runtime_config.llm_model

    def _get_options(self) -> dict:
        """Read live options from runtime_config on every call."""
        from core.runtime_config import runtime_config
        return runtime_config.get_llm_options()

    def _build_messages(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[List[Dict]] = None,
    ) -> List[Dict]:
        messages: List[Dict] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": prompt})
        return messages

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[List[Dict]] = None,
    ) -> str:
        """Single-shot generation — fully async, no executor."""
        messages = self._build_messages(prompt, system_prompt, history)
        try:
            response = await self.client.chat(
                model=self.model,
                messages=messages,
                options=self._get_options(),
                keep_alive=-1,
            )
            # Support both object and dict response shapes
            if hasattr(response, "message"):
                return response.message.content
            return response["message"]["content"]
        except Exception as e:
            logger.error(f"OllamaClient.generate error: {e}")
            raise

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[List[Dict]] = None,
    ) -> AsyncGenerator[str, None]:
        """
        True async streaming generator.
        Yields tokens as they arrive — no run_in_executor, no blocking.
        """
        messages = self._build_messages(prompt, system_prompt, history)
        try:
            async for chunk in await self.client.chat(
                model=self.model,
                messages=messages,
                stream=True,
                options=self._get_options(),
                keep_alive=-1,
            ):
                if hasattr(chunk, "message"):
                    token = chunk.message.content
                else:
                    token = chunk.get("message", {}).get("content", "")
                if token:
                    yield token
        except Exception as e:
            logger.error(f"OllamaClient.generate_stream error: {e}")
            raise

    async def generate_json(
        self,
        prompt: str,
        schema: dict,
        system_prompt: Optional[str] = None,
    ) -> dict:
        """JSON-mode generation — used sparingly (intent classifier no longer calls this)."""
        messages: List[Dict] = []
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt + "\nRespond in valid JSON only.",
            })
        messages.append({"role": "user", "content": prompt})

        try:
            response = await self.client.chat(
                model=self.model,
                messages=messages,
                format="json",
                options=self._get_options(),
                keep_alive=-1,
            )
            raw = (
                response.message.content
                if hasattr(response, "message")
                else response["message"]["content"]
            )
            return json.loads(raw)
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"OllamaClient.generate_json fallback: {e}")
            return {}
