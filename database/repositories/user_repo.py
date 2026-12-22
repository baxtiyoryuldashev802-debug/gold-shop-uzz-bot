from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, UserRole


class UserRepository:
    """Data access layer for User entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: int) -> User | None:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_or_create(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str,
        default_role: UserRole = UserRole.CUSTOMER,
    ) -> tuple[User, bool]:
        user = await self.get_by_telegram_id(telegram_id)
        if user:
            changed = False
            if user.username != username:
                user.username = username
                changed = True
            if full_name and user.full_name != full_name:
                user.full_name = full_name
                changed = True
            if changed:
                await self.session.commit()
            return user, False

        user = User(
            telegram_id=telegram_id,
            username=username,
            full_name=full_name or "Foydalanuvchi",
            role=default_role,
            language="uz",
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user, True

    async def set_language(self, telegram_id: int, language: str) -> None:
        await self.session.execute(
            update(User).where(User.telegram_id == telegram_id).values(language=language)
        )
        await self.session.commit()

    async def set_role(self, telegram_id: int, role: UserRole) -> User | None:
        user = await self.get_by_telegram_id(telegram_id)
        if not user:
            return None
        user.role = role
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def set_banned(self, telegram_id: int, is_banned: bool) -> User | None:
        user = await self.get_by_telegram_id(telegram_id)
        if not user:
            return None
        user.is_banned = is_banned
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def list_by_role(self, role: UserRole) -> list[User]:
        result = await self.session.execute(
            select(User).where(User.role == role).order_by(User.created_at.asc())
        )
        return list(result.scalars().all())

    async def list_admins(self) -> list[User]:
        result = await self.session.execute(
            select(User)
            .where(User.role.in_([UserRole.OWNER, UserRole.DEVELOPER]))
            .order_by(User.role.asc(), User.created_at.asc())
        )
        return list(result.scalars().all())

    async def list_recent_customers(self, limit: int = 20, offset: int = 0) -> list[User]:
        result = await self.session.execute(
            select(User)
            .where(User.role == UserRole.CUSTOMER)
            .order_by(User.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_all(self) -> int:
        result = await self.session.execute(select(func.count(User.id)))
        return int(result.scalar_one())

    async def count_banned(self) -> int:
        result = await self.session.execute(
            select(func.count(User.id)).where(User.is_banned.is_(True))
        )
        return int(result.scalar_one())
