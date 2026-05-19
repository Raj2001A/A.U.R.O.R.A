from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from memory.db_session import Base
from datetime import datetime

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True)

class Fact(Base):
    __tablename__ = "facts"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String, index=True) # e.g., "personal", "project"
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    confidence = Column(Integer, default=5) # 1-5 scale

class Task(Base):
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    description = Column(Text, nullable=True)
    due_date = Column(DateTime, nullable=True)
    status = Column(String, default="pending") # pending, completed
    created_at = Column(DateTime, default=datetime.utcnow)

class UserDirective(Base):
    """
    User-defined personalization directives (Master Protocols).
    Injected into every LLM system prompt, sorted by priority.
    Examples: bio, job, preferred_tonality, humor_level, boss_mode
    """
    __tablename__ = "user_directives"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, index=True)       # e.g., "bio", "boss_mode"
    value = Column(Text)                                  # The directive content
    priority = Column(Integer, default=5)                 # 1 = highest priority
    created_at = Column(DateTime, default=datetime.utcnow)
