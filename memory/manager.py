from memory.vector_store import VectorStore
from memory.long_term_store import LongTermStore
from memory.db_session import AsyncSessionLocal
from logs.logger import logger
from typing import Optional

class MemoryManager:
    """
    High-level memory interface.
    
    Legacy blocking logic (detect_memorizable_content, propose_memory, etc.) 
    has been replaced by the autonomous OpenClaw 'save_memory' tool in Phase 8.
    """
    
    def __init__(self, vector_store: VectorStore):
        self.vector_store = vector_store
