from abc import ABC, abstractmethod

class TTSBase(ABC):
    @abstractmethod
    async def speak(self, text: str) -> str:
        """Returns path to audio file"""
        pass

class MockTTS(TTSBase):
    async def speak(self, text: str) -> str:
        # Real implementation would use coqui-ai or gTTS
        return "temp_audio/response_mock.mp3"

def get_tts_handler():
    return MockTTS()
