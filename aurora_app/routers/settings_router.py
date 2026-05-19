"""
aurora_app/routers/settings_router.py
Live configuration API — no server restart needed.
Controls LLM engine parameters and voice profile.
"""

from fastapi import APIRouter, Depends
import httpx
from aurora_app.schemas import SettingsUpdate
from auth.dependencies import get_current_user
from core.runtime_config import runtime_config

router = APIRouter(
    prefix="/settings",
    tags=["settings"]
)

# Curated voice list — premium selection, not the full 400+ dump
AVAILABLE_VOICES = [
    {"id": "en-GB-SoniaNeural", "name": "Sonia", "accent": "British", "gender": "Female"},
    {"id": "en-GB-RyanNeural", "name": "Ryan", "accent": "British", "gender": "Male"},
    {"id": "en-US-AriaNeural", "name": "Aria", "accent": "American", "gender": "Female"},
    {"id": "en-US-GuyNeural", "name": "Guy", "accent": "American", "gender": "Male"},
    {"id": "en-US-JennyNeural", "name": "Jenny", "accent": "American", "gender": "Female"},
    {"id": "en-AU-NatashaNeural", "name": "Natasha", "accent": "Australian", "gender": "Female"},
    {"id": "en-IN-NeerjaNeural", "name": "Neerja", "accent": "Indian", "gender": "Female"},
    {"id": "en-IN-PrabhatNeural", "name": "Prabhat", "accent": "Indian", "gender": "Male"},
    {"id": "en-IE-EmilyNeural", "name": "Emily", "accent": "Irish", "gender": "Female", "note": "Default — F.R.I.D.A.Y"},
    {"id": "en-ZA-LeahNeural", "name": "Leah", "accent": "South African", "gender": "Female"},
]


@router.get("/")
async def get_settings(current_user: dict = Depends(get_current_user)):
    """Return current runtime configuration + available voices."""
    return {
        "config": runtime_config.to_dict(),
        "available_voices": AVAILABLE_VOICES,
    }


@router.put("/")
async def update_settings(update: SettingsUpdate, current_user: dict = Depends(get_current_user)):
    """Live-update LLM and voice parameters. Changes apply immediately."""
    changes = runtime_config.update(**update.model_dump(exclude_none=True))
    return {
        "status": "updated",
        "changes": changes,
        "config": runtime_config.to_dict(),
    }

@router.get("/models")
async def get_ollama_models(current_user: dict = Depends(get_current_user)):
    """Proxy to Ollama to bypass CORS issues on the frontend."""
    from config.settings import settings
    async with httpx.AsyncClient() as client:
        try:
            res = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=5.0)
            return res.json()
        except Exception as e:
            return {"models": []}
