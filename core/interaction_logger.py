from pathlib import Path
import json
import logging
from datetime import datetime
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

class InteractionLogger:
    """
    Logs user-assistant interactions to a JSONL file.
    This data is CRITICAL for future fine-tuning of PersonaPlex.
    """
    
    def __init__(self, log_dir: str = "memory_data/training_logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.current_log_file = self.log_dir / "interactions.jsonl"
    
    async def log_interaction(self, user_id: int, session_id: str, user_input: str, assistant_response: str, metadata: dict = None):
        """Append a single interaction to the log."""
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": user_id,
            "session_id": session_id,
            "role_user": "user",
            "content_user": user_input,
            "role_assistant": "assistant",
            "content_assistant": assistant_response,
            "metadata": metadata or {}
        }
        
        try:
            with open(self.current_log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            logger.error(f"Failed to log interaction: {e}")

_logger_instance = None

def get_interaction_logger():
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = InteractionLogger()
    return _logger_instance
