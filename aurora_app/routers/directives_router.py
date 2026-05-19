"""
aurora_app/routers/directives_router.py
User Directives API — Master Protocols for personalization.
Directives are injected into every LLM system prompt.
"""

from fastapi import APIRouter, HTTPException, Depends
from aurora_app.schemas import DirectiveCreate
from auth.dependencies import get_current_user
from memory.db_session import AsyncSessionLocal
from memory.long_term_store import LongTermStore

router = APIRouter(
    prefix="/directives",
    tags=["directives"]
)


@router.get("/")
async def get_directives(current_user: dict = Depends(get_current_user)):
    """Retrieve all user directives (Master Protocols)."""
    async with AsyncSessionLocal() as db:
        store = LongTermStore(db)
        directives = await store.get_directives()
        return {
            "directives": [
                {
                    "id": d.id,
                    "key": d.key,
                    "value": d.value,
                    "priority": d.priority,
                    "created_at": d.created_at,
                }
                for d in directives
            ]
        }


@router.post("/")
async def upsert_directive(
    directive: DirectiveCreate,
    current_user: dict = Depends(get_current_user),
):
    """Create or update a directive by key. Upsert semantics."""
    async with AsyncSessionLocal() as db:
        store = LongTermStore(db)
        result = await store.upsert_directive(
            key=directive.key,
            value=directive.value,
            priority=directive.priority,
        )
        # Invalidate context builder cache so directives are picked up immediately
        from core.conversation_manager import conversation_manager
        conversation_manager.context_builder.invalidate_directive_cache()

        return {"status": "saved", "key": directive.key}


@router.delete("/{directive_id}")
async def delete_directive(
    directive_id: int,
    current_user: dict = Depends(get_current_user),
):
    """Delete a specific directive."""
    async with AsyncSessionLocal() as db:
        store = LongTermStore(db)
        success = await store.delete_directive(directive_id)
        if not success:
            raise HTTPException(status_code=404, detail="Directive not found.")

        from core.conversation_manager import conversation_manager
        conversation_manager.context_builder.invalidate_directive_cache()

        return {"status": "deleted", "directive_id": directive_id}
