from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message, TelegramObject

from database.models import User, UserRole
from services.i18n import Translator


class RoleFilter(BaseFilter):
    """Filter updates by database user role (verified via Telegram ID)."""

    def __init__(self, *roles: UserRole) -> None:
        self.roles = set(roles)

    async def __call__(self, event: TelegramObject, db_user: User | None = None) -> bool:
        if db_user is None:
            return False
        return db_user.role in self.roles


class MenuButtonFilter(BaseFilter):
    """Match message text against all localized labels for a given menu key."""

    def __init__(self, key: str) -> None:
        self.key = key

    async def __call__(
        self, message: Message, translator: Translator | None = None
    ) -> bool:
        if not message.text or translator is None:
            return False
        return message.text in translator.all_labels_for_key(self.key)
