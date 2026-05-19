import aiofiles
import os
import uuid
from pathlib import Path
from elevenlabs.client import AsyncElevenLabs
from config.settings import settings
from voice.tts_handler import TTSBase
import logging

logger = logging.getLogger(settings.APP_NAME)

class ElevenLabsTTS(TTSBase):
    """
    ElevenLabs TTS implementation for ultra-realistic, low latency voice cloning.
    """
    def __init__(self):
        self.output_dir = settings.BASE_DIR / "static" / "audio"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _get_api_key(self) -> str:
        from core.runtime_config import runtime_config
        return runtime_config.elevenlabs_api_key

    def _get_voice_id(self) -> str:
        from core.runtime_config import runtime_config
        return runtime_config.elevenlabs_voice_id or "EXAVITQu4vr4xnSDxMaL" # Bella fallback

    async def speak(self, text: str) -> str:
        api_key = self._get_api_key()
        if not api_key:
            logger.error("ElevenLabs API Key missing but TTS Engine is set to elevenlabs.")
            raise ValueError("ElevenLabs API Key is missing. Update it via the Settings UI or .env.")

        voice_id = self._get_voice_id()
        filename = f"tts_{uuid.uuid4().hex[:8]}.mp3"
        filepath = self.output_dir / filename

        logger.info(f"ElevenLabs TTS: Generating audio for '{text[:20]}...' [Voice: {voice_id}]")

        try:
            client = AsyncElevenLabs(api_key=api_key)
            audio = await client.generate(
                text=text,
                voice=voice_id,
                model="eleven_turbo_v2_5", # Turbo for lowest latency (~400ms)
                output_format="mp3_44100_128",
            )
            
            # Write generator stream to file asynchronously
            async with aiofiles.open(filepath, "wb") as f:
                async for chunk in audio:
                    if chunk:
                        await f.write(chunk)
            
            return f"/static/audio/{filename}"
        except Exception as e:
            logger.error(f"ElevenLabs TTS Error: {e}")
            raise

_tts_instance = None

def get_tts_handler():
    global _tts_instance
    if _tts_instance is None:
        _tts_instance = ElevenLabsTTS()
    return _tts_instance
