from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from aurora_app.schemas import ChatRequest
from auth.dependencies import get_current_user
from core.conversation_manager import conversation_manager
import json
import uuid

router = APIRouter(
    prefix="/chat",
    tags=["chat"]
)

@router.post("/stream")
async def chat_stream(request: ChatRequest, current_user: dict = Depends(get_current_user)):
    """SSE endpoint — streams tokens as they arrive from the LLM."""
    session_id = request.session_id or str(uuid.uuid4())
    user_id = current_user.get("id", 1)

    async def event_generator():
        full_response = ""
        # Start a heartbeat background task or use a timeout-loop
        import asyncio
        
        # Use a task to wrap the stream so we can heartbeat in parallel
        stream_iter = conversation_manager.process_input_stream(
            request.message, user_id, session_id
        ).__aiter__()

        while True:
            try:
                # Wait for a token with a timeout to send heartbeats
                token = await asyncio.wait_for(stream_iter.__anext__(), timeout=15.0)
                full_response += token
                yield f"data: {json.dumps({'token': token})}\n\n"
            except asyncio.TimeoutError:
                # Send a heartbeat comment to keep the connection alive
                yield ": heartbeat\n\n"
            except StopAsyncIteration:
                break

        yield f"data: {json.dumps({'done': True, 'full': full_response})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
