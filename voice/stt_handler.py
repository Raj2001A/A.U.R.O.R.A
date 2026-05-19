from abc import ABC, abstractmethod

class STTBase(ABC):
    @abstractmethod
    async def transcribe(self, audio_path: str) -> str:
        pass

class MockSTT(STTBase):
    async def transcribe(self, audio_path: str) -> str:
        # Real implementation would use Whisper or API
        return "This is a simulated transcription of the audio."
        
def get_stt_handler():
    return MockSTT()
