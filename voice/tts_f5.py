import uuid
import shutil
from pathlib import Path
from gradio_client import Client, handle_file
from config.settings import settings
from voice.tts_handler import TTSBase
import logging
import time

logger = logging.getLogger(settings.APP_NAME)

class F5TTS(TTSBase):
    """
    Zero-shot voice cloning using the free Hugging Face E2-F5-TTS Space.
    Requires no subscription. Extracts voice from a reference wav file.
    """
    def __init__(self):
        self.output_dir = settings.BASE_DIR / "static" / "audio"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ref_audio_path = settings.MEMORY_DIR / "friday_sample.wav"
        
        # Initialize client lazily to speed up boot
        self.client = None

    async def speak(self, text: str) -> str:
        if not self.ref_audio_path.exists():
            logger.error(f"F5 TTS requires reference audio at {self.ref_audio_path}")
            raise FileNotFoundError("Reference voice sample 'friday_sample.wav' missing from memory_data.")

        if self.client is None:
            logger.info("Initializing F5-TTS Gradio Client...")
            self.client = Client("mrfakename/E2-F5-TTS")

        filename = f"tts_{uuid.uuid4().hex[:8]}.wav"
        filepath = self.output_dir / filename

        logger.info(f"F5-TTS: Generating cloned audio for '{text[:20]}...'")

        try:
            t0 = time.time()
            # Predict creates the audio in a temp directory
            # We don't have the exact transcript of the friday_sample.wav, but passing
            # a generic reference text or empty string works for E2-F5.
            result = self.client.predict(
                ref_audio=handle_file(str(self.ref_audio_path)),
                ref_text="Boss, the systems are online.", # Generic filler text
                gen_text=text,
                remove_silence=False,
                api_name="/predict"
            )
            
            # The result is the path to the generated wav file
            src_path = result[0] if isinstance(result, tuple) else result
            shutil.copy(src_path, filepath)
            
            logger.info(f"F5-TTS Generation Complete. Latency: {time.time() - t0:.2f}s")
            return f"/static/audio/{filename}"
        except Exception as e:
            logger.error(f"F5-TTS Error: {e}")
            raise

_f5_instance = None

def get_tts_handler():
    global _f5_instance
    if _f5_instance is None:
        _f5_instance = F5TTS()
    return _f5_instance
