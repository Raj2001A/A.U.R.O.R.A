from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from memory.models import User
from auth.security import get_password_hash

class IdentityStore:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_by_username(self, username: str):
        result = await self.db.execute(select(User).where(User.username == username))
        return result.scalars().first()

    async def create_user(self, username: str, password: str):
        existing = await self.get_user_by_username(username)
        if existing:
            return existing
        
        hashed_pw = get_password_hash(password)
        new_user = User(username=username, hashed_password=hashed_pw)
        self.db.add(new_user)
        await self.db.commit()
        await self.db.refresh(new_user)
        return new_user
