from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from config import Config
from database.models import UserRole
from database.repositories.misc_repo import MiscRepository
from database.repositories.user_repo import UserRepository
from services.i18n import Translator

logger = logging.getLogger(__name__)


class ContextMiddleware(BaseMiddleware):
    """Inject DB session, current User, Config, and Translator into every update."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        cfg: Config,
        translator: Translator,
    ) -> None:
        self.session_factory = session_factory
        self.cfg = cfg
        self.translator = translator

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user")
        async with self.session_factory() as session:
            data["session"] = session
            data["cfg"] = self.cfg
            data["translator"] = self.translator

            if tg_user is not None:
                user_repo = UserRepository(session)
                default_role = UserRole.CUSTOMER
                if tg_user.id in self.cfg.owner_ids:
                    default_role = UserRole.OWNER
                elif tg_user.id in self.cfg.developer_ids:
                    default_role = UserRole.DEVELOPER

                user, _ = await user_repo.get_or_create(
                    telegram_id=tg_user.id,
                    username=tg_user.username,
                    full_name=tg_user.full_name,
                    default_role=default_role,
                )

                # Always enforce .env Owner/Developer pins by Telegram ID
                if tg_user.id in self.cfg.owner_ids and user.role != UserRole.OWNER:
                    user = await user_repo.set_role(tg_user.id, UserRole.OWNER) or user
                elif (
                    tg_user.id in self.cfg.developer_ids
                    and user.role == UserRole.CUSTOMER
                ):
                    user = await user_repo.set_role(tg_user.id, UserRole.DEVELOPER) or user

                data["db_user"] = user
                data["lang"] = user.language

                if user.is_banned and user.role == UserRole.CUSTOMER:
                    text = self.translator.get(user.language, "banned")
                    if isinstance(event, Message):
                        await event.answer(text)
                    elif isinstance(event, CallbackQuery):
                        await event.answer(text, show_alert=True)
                    return None

                if user.role == UserRole.CUSTOMER:
                    misc_repo = MiscRepository(session)
                    maintenance = await misc_repo.get_setting("maintenance_mode", "off")
                    if maintenance.lower() == "on":
                        text = self.translator.get(user.language, "maintenance")
                        if isinstance(event, Message):
                            await event.answer(text, parse_mode="HTML")
                        elif isinstance(event, CallbackQuery):
                            await event.answer(text, show_alert=True)
                        return None

            return await handler(event, data)
