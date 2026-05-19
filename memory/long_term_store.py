from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import delete as sa_delete
from memory.models import Fact, UserDirective


class LongTermStore:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Facts ─────────────────────────────────────────────────────────────────

    async def add_fact(self, content: str, category: str = "general"):
        fact = Fact(content=content, category=category)
        self.db.add(fact)
        await self.db.commit()
        return fact

    async def get_facts(self, limit: int = 10):
        result = await self.db.execute(select(Fact).order_by(Fact.created_at.desc()).limit(limit))
        return result.scalars().all()

    async def delete_fact(self, fact_id: int):
        fact = await self.db.get(Fact, fact_id)
        if fact:
            await self.db.delete(fact)
            await self.db.commit()
            return True
        return False

    # ── User Directives (Master Protocols) ────────────────────────────────────

    async def get_directives(self):
        """Fetch all directives sorted by priority (1 = highest)."""
        result = await self.db.execute(
            select(UserDirective).order_by(UserDirective.priority.asc())
        )
        return result.scalars().all()

    async def upsert_directive(self, key: str, value: str, priority: int = 5):
        """Insert or update a directive by key."""
        result = await self.db.execute(
            select(UserDirective).where(UserDirective.key == key)
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.value = value
            existing.priority = priority
        else:
            directive = UserDirective(key=key, value=value, priority=priority)
            self.db.add(directive)

        await self.db.commit()
        return existing or directive

    async def delete_directive(self, directive_id: int):
        directive = await self.db.get(UserDirective, directive_id)
        if directive:
            await self.db.delete(directive)
            await self.db.commit()
            return True
        return False
