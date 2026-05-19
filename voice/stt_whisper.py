"""
voice/stt_whisper.py
faster-whisper STT optimized for CPU.
- beam_size=1  (greedy decoding — much faster, negligible accuracy loss for tiny.en)
- vad_filter=True  (built-in Voice Activity Detection strips silence before processing)
- condition_on_previous_text=False  (prevents context carry-over, saves memory bandwidth)
"""

import asyncio
import logging
from faster_whisper import WhisperModel
from voice.stt_handler import STTBase
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)


class FasterWhisperSTT(STTBase):
    def __init__(self):
        logger.info(
            f"Loading Whisper: model={settings.STT_MODEL_SIZE} "
            f"device={settings.STT_DEVICE} compute={settings.STT_COMPUTE_TYPE}"
        )
        self.model = WhisperModel(
            settings.STT_MODEL_SIZE,
            device=settings.STT_DEVICE,
            compute_type=settings.STT_COMPUTE_TYPE,
        )
        logger.info("Whisper model ready.")

    def _transcribe_sync(self, audio_path: str) -> str:
        """
        Blocking transcription — runs in executor so FastAPI loop is never blocked.
        Key optimizations for CPU speed:
        - beam_size=1: greedy decoding, ~2-3x faster than beam_size=5
        - vad_filter: strips silence before Whisper processes —
                      shorter audio = faster transcription
        - condition_on_previous_text=False: no context accumulation overhead
        """
        segments, info = self.model.transcribe(
            audio_path,
            beam_size=1,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 300},
            condition_on_previous_text=False,
        )
        text = " ".join(seg.text for seg in segments).strip()
        logger.info(f"Transcribed ({info.language}, {info.duration:.1f}s audio): {text!r}")
        return text

    async def transcribe(self, audio_path: str) -> str:
        """Non-blocking async wrapper."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._transcribe_sync, audio_path)


# ── Singleton — model stays loaded in RAM between requests ───────────────────
_stt_instance: FasterWhisperSTT | None = None


def get_stt_handler() -> FasterWhisperSTT:
    global _stt_instance
    if _stt_instance is None:
        _stt_instance = FasterWhisperSTT()
    return _stt_instance
