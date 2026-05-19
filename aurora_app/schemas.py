from pydantic import BaseModel
from typing import Optional, List


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class SpeakRequest(BaseModel):
    text: str


class ChatResponse(BaseModel):
    response_text: str
    audio_url: Optional[str] = None
    conversation_id: str


class VoiceResponse(BaseModel):
    text_transcription: str
    response_text: str
    audio_url: Optional[str] = None


class SettingsUpdate(BaseModel):
    """Partial update for runtime config — all fields optional."""
    llm_model: Optional[str] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    num_ctx: Optional[int] = None
    tts_engine: Optional[str] = None
    voice_id: Optional[str] = None
    voice_rate: Optional[str] = None
    voice_pitch: Optional[str] = None
    elevenlabs_api_key: Optional[str] = None
    elevenlabs_voice_id: Optional[str] = None


class DirectiveCreate(BaseModel):
    key: str           # e.g., "bio", "boss_mode", "humor_level"
    value: str         # The directive content
    priority: int = 5  # 1 = highest priority injection order
