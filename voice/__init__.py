from voice.stt_whisper import get_stt_handler

def get_stt():
    return get_stt_handler()

def get_tts():
    from core.runtime_config import runtime_config
    if runtime_config.tts_engine == "elevenlabs":
        from voice.tts_elevenlabs import get_tts_handler
        return get_tts_handler()
    elif runtime_config.tts_engine == "f5":
        from voice.tts_f5 import get_tts_handler
        return get_tts_handler()
    else:
        from voice.tts_edge import get_tts_handler
        return get_tts_handler()
