from fastapi import APIRouter, HTTPException, Depends
from auth.dependencies import get_current_user
from memory.db_session import AsyncSessionLocal
from memory.long_term_store import LongTermStore

router = APIRouter(
    prefix="/memory",
    tags=["memory"]
)

@router.get("/facts")
async def get_memory_facts(current_user: dict = Depends(get_current_user)):
    """Retrieve all stored facts about the user."""
    async with AsyncSessionLocal() as db:
        store = LongTermStore(db)
        facts = await store.get_facts(limit=100)
        return {"facts": [{"id": f.id, "content": f.content, "category": f.category, "created_at": str(f.created_at)} for f in facts]}

@router.delete("/facts/{fact_id}")
async def delete_memory_fact(fact_id: int, current_user: dict = Depends(get_current_user)):
    """Delete a specific stored fact by ID."""
    async with AsyncSessionLocal() as db:
        store = LongTermStore(db)
        success = await store.delete_fact(fact_id)
        if not success:
            raise HTTPException(status_code=404, detail="Fact not found.")
        return {"status": "success", "message": "Memory erased."}

@router.get("/documents")
async def get_ingested_documents(current_user: dict = Depends(get_current_user)):
    """List all document chunks stored in ChromaDB for the Knowledge Base UI."""
    try:
        from memory.vector_store import VectorStore
        vs = VectorStore()
        if vs._use_fallback:
            # Fallback mode: return entries from in-memory store by source
            docs = {}
            for item in vs._fallback_store:
                src = item["metadata"].get("source", "unknown")
                if src not in docs:
                    docs[src] = {"filename": src, "id": src, "chunks": 0}
                docs[src]["chunks"] += 1
            return {"documents": list(docs.values())}

        # ChromaDB mode: get all metadata and aggregate by source
        results = vs.collection.get(include=["metadatas"])
        docs = {}
        for meta in (results.get("metadatas") or []):
            if not meta:
                continue
            src = meta.get("source", "unknown")
            if src not in docs:
                docs[src] = {"filename": src, "id": src, "chunks": 0}
            if meta.get("type") == "document_chunk":
                docs[src]["chunks"] += 1
        return {"documents": list(docs.values())}
    except Exception as e:
        return {"documents": []}

