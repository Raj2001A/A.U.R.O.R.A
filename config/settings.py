from pydantic_settings import BaseSettings
from typing import Optional
from pathlib import Path

class Settings(BaseSettings):
    # App Config
    APP_NAME: str = "A.U.R.O.R.A"
    DEBUG: bool = True
    API_PREFIX: str = "/api/v1"

    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    LOG_DIR: Path = BASE_DIR / "logs"
    MEMORY_DIR: Path = BASE_DIR / "memory_data"

    # Security
    SECRET_KEY: str = "change_this_to_a_secure_random_key_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 40320  # 1 month for personal use

    # Database
    DATABASE_URL: str = f"sqlite+aiosqlite:///{MEMORY_DIR}/aurora.db"
    VECTOR_DB_PATH: str = str(MEMORY_DIR / "chroma_db")

    # LLM Config — Qwen 2.5 7B (Aurora fine-tune) optimized for Ryzen 7
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_MODEL: str = "aurora"            # Created via: ollama create aurora -f Modelfile
    LLM_NUM_THREADS: int = 8             # Ryzen 7 physical core count
    LLM_NUM_CTX: int = 2048             # Capped to dramatically improve time-to-first-token
    LLM_TEMPERATURE: float = 0.65        # Warm enough for natural conversation, precise enough for tasks

    # Intent Classifier — zero-shot sentence-transformer (no LLM needed)
    INTENT_MODEL: str = "paraphrase-MiniLM-L3-v2"

    # STT Config — configurable for experimentation
    STT_MODEL_SIZE: str = "tiny.en"      # tiny.en = fastest on CPU with good English accuracy
    STT_DEVICE: str = "cpu"
    STT_COMPUTE_TYPE: str = "int8"

    # TTS Engine Configuration
    TTS_ENGINE: str = "edge"  # 'edge', 'elevenlabs', or 'f5'
    ELEVENLABS_API_KEY: Optional[str] = None
    ELEVENLABS_VOICE_ID: Optional[str] = None

    class Config:
        env_file = ".env"
        case_sensitive = True

print("DEBUG: Initializing Settings...")
settings = Settings()
print("DEBUG: Settings initialized.")

# Ensure directories exist
settings.LOG_DIR.mkdir(parents=True, exist_ok=True)
settings.MEMORY_DIR.mkdir(parents=True, exist_ok=True)
