"""
core/runtime_config.py
In-memory runtime configuration for live LLM and voice tuning.
Modified via the /api/v1/settings endpoint — changes apply immediately
to every subsequent LLM call and TTS call without server restart.
"""

import logging
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)


class RuntimeConfig:
    """Live-tunable parameters. Read by OllamaClient and EdgeTTS on every call."""

    def __init__(self):
        # LLM Engine parameters (defaults from settings)
        self.llm_model: str = settings.LLM_MODEL
        self.temperature: float = settings.LLM_TEMPERATURE
        self.top_p: float = 0.9
        self.num_ctx: int = settings.LLM_NUM_CTX

        # Voice parameters — F.R.I.D.A.Y (Irish female, crisp & precise)
        self.tts_engine: str = settings.TTS_ENGINE
        self.voice_id: str = "en-IE-EmilyNeural"
        self.voice_rate: str = "+5%"
        self.voice_pitch: str = "+0Hz"
        self.elevenlabs_api_key: str | None = settings.ELEVENLABS_API_KEY
        self.elevenlabs_voice_id: str | None = settings.ELEVENLABS_VOICE_ID

    def update(self, **kwargs) -> dict:
        """Update config fields. Returns dict of what changed."""
        changed = {}
        for key, value in kwargs.items():
            if hasattr(self, key) and value is not None:
                old = getattr(self, key)
                if old != value:
                    setattr(self, key, value)
                    changed[key] = {"old": old, "new": value}
                    logger.info(f"RuntimeConfig: {key} changed {old} → {value}")
        return changed

    def to_dict(self) -> dict:
        return {
            "llm_model": self.llm_model,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "num_ctx": self.num_ctx,
            "tts_engine": self.tts_engine,
            "voice_id": self.voice_id,
            "voice_rate": self.voice_rate,
            "voice_pitch": self.voice_pitch,
            "elevenlabs_api_key": self.elevenlabs_api_key,
            "elevenlabs_voice_id": self.elevenlabs_voice_id,
        }

    def get_llm_options(self) -> dict:
        """Returns the options dict for Ollama per-request injection."""
        # For tiny SLMs, we restrict the context even further to make KV cache allocation instant
        ctx = 1024 if "1b" in self.llm_model.lower() or "0.5b" in self.llm_model.lower() else self.num_ctx
        
        return {
            "num_ctx": ctx,
            "temperature": self.temperature,
            "top_p": self.top_p,
            # Removed explicit num_thread=8 to let Ollama natively auto-detect optimal CPU threading
        }


# Singleton — shared across all request handlers
runtime_config = RuntimeConfig()
