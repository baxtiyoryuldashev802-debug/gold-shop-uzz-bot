from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.models import AdminLog, BotSetting, Review


class MiscRepository:
    """Data access layer for Reviews, BotSettings, and AdminLogs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # --- Reviews ---
    async def create_review(
        self,
        user_id: int,
        rating: int,
        comment: str,
        order_id: int | None = None,
        is_approved: bool = True,
    ) -> Review:
        review = Review(
            user_id=user_id,
            order_id=order_id,
            rating=max(1, min(5, rating)),
            comment=comment.strip(),
            is_approved=is_approved,
        )
        self.session.add(review)
        await self.session.commit()
        await self.session.refresh(review)
        return review

    async def list_reviews(self, only_approved: bool = True, limit: int = 10) -> list[Review]:
        stmt = select(Review).options(selectinload(Review.user))
        if only_approved:
            stmt = stmt.where(Review.is_approved.is_(True))
        stmt = stmt.order_by(Review.created_at.desc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def toggle_review(self, review_id: int) -> Review | None:
        result = await self.session.execute(select(Review).where(Review.id == review_id))
        review = result.scalar_one_or_none()
        if not review:
            return None
        review.is_approved = not review.is_approved
        await self.session.commit()
        await self.session.refresh(review)
        return review

    async def delete_review(self, review_id: int) -> bool:
        result = await self.session.execute(select(Review).where(Review.id == review_id))
        review = result.scalar_one_or_none()
        if not review:
            return False
        await self.session.delete(review)
        await self.session.commit()
        return True

    # --- Bot Settings ---
    async def get_setting(self, key: str, default: str = "") -> str:
        result = await self.session.execute(
            select(BotSetting).where(BotSetting.key == key)
        )
        setting = result.scalar_one_or_none()
        return setting.value if setting else default

    async def set_setting(self, key: str, value: str) -> BotSetting:
        result = await self.session.execute(
            select(BotSetting).where(BotSetting.key == key)
        )
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = value
        else:
            setting = BotSetting(key=key, value=value)
            self.session.add(setting)
        await self.session.commit()
        await self.session.refresh(setting)
        return setting

    async def list_settings(self) -> list[BotSetting]:
        result = await self.session.execute(
            select(BotSetting).order_by(BotSetting.key.asc())
        )
        return list(result.scalars().all())

    # --- Admin Logs ---
    async def add_log(self, admin_telegram_id: int, action: str, details: str = "") -> AdminLog:
        log = AdminLog(
            admin_telegram_id=admin_telegram_id,
            action=action,
            details=details,
        )
        self.session.add(log)
        await self.session.commit()
        await self.session.refresh(log)
        return log

    async def list_logs(self, limit: int = 20) -> list[AdminLog]:
        result = await self.session.execute(
            select(AdminLog).order_by(AdminLog.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())
