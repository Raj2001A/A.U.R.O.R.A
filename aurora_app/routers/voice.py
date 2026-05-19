from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from aurora_app.schemas import VoiceResponse
from auth.dependencies import get_current_user
from voice import get_stt, get_tts
import shutil
from pathlib import Path
import uuid

router = APIRouter(
    prefix="/voice",
    tags=["voice"]
)

TEMP_DIR = Path("temp_audio")
TEMP_DIR.mkdir(exist_ok=True)


@router.post("/", response_model=VoiceResponse)
async def voice_endpoint(file: UploadFile = File(...), current_user: dict = Depends(get_current_user)):
    # 1. Save temp file
    file_id = str(uuid.uuid4())
    file_path = TEMP_DIR / f"{file_id}_{file.filename}"
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 2. STT (Transcribe)
    stt = get_stt()
    text = await stt.transcribe(str(file_path))
    
    # 3. Core Logic (Orchestrator)
    # We reuse the conversation manager logic
    from core.conversation_manager import conversation_manager
    user_id = current_user.get("id", 1)
    
    response_text = await conversation_manager.process_input(
        user_input=text, 
        user_id=user_id,
        session_id=f"voice_{user_id}" 
    )
    
    # 4. TTS (Speak)
    tts = get_tts()
    audio_path = await tts.speak(response_text)
    
    return VoiceResponse(
        text_transcription=text,
        response_text=response_text,
        audio_url=audio_path
    )

from aurora_app.schemas import SpeakRequest

@router.post("/speak")
async def speak_text(request: SpeakRequest, current_user: dict = Depends(get_current_user)):
    """Convert input text directly to audio."""
    tts = get_tts()
    audio_path = await tts.speak(request.text)
    return {"audio_url": audio_path}
