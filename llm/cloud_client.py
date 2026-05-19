"""
llm/cloud_client.py
Cloud LLM client using openai.AsyncOpenAI.
Supports Groq, OpenAI, or any OpenAI-compatible API.
"""

import os
import json
from typing import Optional, List, Dict, AsyncGenerator
from llm.base_llm_client import BaseLLMClient
import logging
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

class CloudLLMClient(BaseLLMClient):
    """
    Async client for Cloud APIs (Groq, OpenAI).
    """

    def __init__(self):
        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise RuntimeError("The 'openai' python package is required for CloudLLMClient. Please install it.")
        
        self.api_key = os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("No API key found for CloudLLMClient. Set GROQ_API_KEY or OPENAI_API_KEY.")
            
        # Determine base URL based on which key is available
        self.base_url = "https://api.groq.com/openai/v1" if os.getenv("GROQ_API_KEY") else "https://api.openai.com/v1"
        self._model = "llama-3.3-70b-versatile" if os.getenv("GROQ_API_KEY") else "gpt-4o-mini"
        
        # Override if user explicitly set a model in config
        from core.runtime_config import runtime_config
        config_model = runtime_config.llm_model
        if config_model and config_model.lower() not in ["aurora", "aurora:latest"]:
            self._model = config_model

        self.client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)

    @property
    def model(self) -> str:
        return self._model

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
        messages = self._build_messages(prompt, system_prompt, history)
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=1024,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"CloudLLMClient.generate error: {e}")
            raise

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        history: Optional[List[Dict]] = None,
    ) -> AsyncGenerator[str, None]:
        messages = self._build_messages(prompt, system_prompt, history)
        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=1024,
                stream=True,
            )
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"CloudLLMClient.generate_stream error: {e}")
            raise

    async def generate_json(
        self,
        prompt: str,
        schema: dict,
        system_prompt: Optional[str] = None,
    ) -> dict:
        messages = self._build_messages(prompt, system_prompt)
        # Instruct model to return JSON
        messages.append({"role": "user", "content": "Respond strictly in JSON format matching the schema."})
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            raw = response.choices[0].message.content
            return json.loads(raw)
        except Exception as e:
            logger.warning(f"CloudLLMClient.generate_json fallback: {e}")
            return {}
