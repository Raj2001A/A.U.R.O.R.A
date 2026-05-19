from fastapi import APIRouter
import time

router = APIRouter(prefix="/health", tags=["health"])

@router.get("/")
async def health_check():
    """System health endpoint for monitoring Aurora's status."""
    status = {
        "status": "ok",
        "timestamp": time.time(),
    }

    # Check memory usage
    try:
        import psutil
        mem = psutil.virtual_memory()
        status["memory"] = {
            "used_gb": round(mem.used / 1e9, 1),
            "total_gb": round(mem.total / 1e9, 1),
            "percent": mem.percent
        }
        status["cpu_percent"] = psutil.cpu_percent(interval=0.1)
    except ImportError:
        status["memory"] = "psutil not installed"

    # Check Ollama connection
    try:
        import ollama
        models = ollama.Client().list()
        model_names = []
        if hasattr(models, 'models'):
            model_names = [m.model for m in models.models]
        elif isinstance(models, dict):
            model_names = [m.get('name', '') for m in models.get('models', [])]
        status["ollama"] = {
            "status": "connected",
            "models": model_names
        }
    except Exception as e:
        status["ollama"] = {"status": "disconnected", "error": str(e)}

    return status
