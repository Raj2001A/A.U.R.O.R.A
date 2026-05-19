from fastapi import APIRouter, HTTPException, Depends
from aurora_app.schemas import ChatRequest, ChatResponse
from auth.dependencies import get_current_user
import uuid

router = APIRouter(
    prefix="/chat",
    tags=["chat"]
)

from core.conversation_manager import conversation_manager

@router.post("/", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, current_user: dict = Depends(get_current_user)):
    conversation_id = request.session_id or str(uuid.uuid4())
    
    user_id = current_user.get("id", 1)
    
    response_text = await conversation_manager.process_input(
        request.message, 
        user_id, 
        session_id=conversation_id
    )
    
    return ChatResponse(
        response_text=response_text,
        conversation_id=conversation_id
    )

@router.get("/sessions")
async def get_sessions(current_user: dict = Depends(get_current_user)):
    """Retrieve all active session summaries."""
    sessions = conversation_manager.get_sessions()
    return {"sessions": sessions}

@router.delete("/sessions/clear")
async def clear_all_sessions(current_user: dict = Depends(get_current_user)):
    """Purge all session histories."""
    count = conversation_manager.clear_all_sessions()
    return {"status": "purged", "sessions_cleared": count}

@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a specific session by ID."""
    success = conversation_manager.delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "deleted", "session_id": session_id}

@router.get("/history")
async def get_history(session_id: str = "default", current_user: dict = Depends(get_current_user)):
    """Retrieve chat history for a specific session."""
    history = conversation_manager._get_session(session_id)
    return {"session_id": session_id, "history": history}
