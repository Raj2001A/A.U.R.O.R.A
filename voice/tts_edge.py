import edge_tts
import uuid
from pathlib import Path
from voice.tts_handler import TTSBase
from config.settings import settings
import logging

logger = logging.getLogger(settings.APP_NAME)

class EdgeTTS(TTSBase):
    def __init__(self):
        self.output_dir = Path("static/audio_cache")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _get_voice_params(self):
        """Read live voice params from runtime_config on every call."""
        from core.runtime_config import runtime_config
        return runtime_config.voice_id, runtime_config.voice_rate, runtime_config.voice_pitch

    async def speak(self, text: str) -> str:
        voice_id, rate, pitch = self._get_voice_params()

        filename = f"{uuid.uuid4()}.mp3"
        output_path = self.output_dir / filename

        communicate = edge_tts.Communicate(text, voice_id, rate=rate, pitch=pitch)
        await communicate.save(str(output_path))

        logger.info(f"TTS: voice={voice_id} rate={rate} pitch={pitch} → {filename}")
        return f"/ui/audio_cache/{filename}"

_tts_instance = None

def get_tts_handler():
    global _tts_instance
    if _tts_instance is None:
        _tts_instance = EdgeTTS()
    return _tts_instance
