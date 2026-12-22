from __future__ import annotations

import json
from pathlib import Path

import pytest

from database.models import User, UserRole
from middlewares.filters import RoleFilter
from services.i18n import Translator


def test_all_locales_have_matching_keys() -> None:
    locales_dir = Path(__file__).resolve().parent.parent / "locales"
    uz = json.loads((locales_dir / "uz.json").read_text(encoding="utf-8"))
    ru = json.loads((locales_dir / "ru.json").read_text(encoding="utf-8"))
    en = json.loads((locales_dir / "en.json").read_text(encoding="utf-8"))

    assert set(uz.keys()) == set(ru.keys()) == set(en.keys())

    translator = Translator(locales_dir)
    assert "GOLD_SHOP" in translator.get("uz", "welcome", name="Test")
    assert "GOLD_SHOP" in translator.get("ru", "welcome", name="Test")
    assert "GOLD_SHOP" in translator.get("en", "welcome", name="Test")


@pytest.mark.asyncio
async def test_role_filter_enforces_strict_permissions() -> None:
    owner_only = RoleFilter(UserRole.OWNER)
    dev_or_owner = RoleFilter(UserRole.DEVELOPER, UserRole.OWNER)

    owner = User(telegram_id=1, full_name="Owner", role=UserRole.OWNER)
    dev = User(telegram_id=2, full_name="Dev", role=UserRole.DEVELOPER)
    cust = User(telegram_id=3, full_name="Cust", role=UserRole.CUSTOMER)

    assert await owner_only(None, db_user=owner) is True
    assert await owner_only(None, db_user=dev) is False
    assert await owner_only(None, db_user=cust) is False

    assert await dev_or_owner(None, db_user=dev) is True
    assert await dev_or_owner(None, db_user=owner) is True
    assert await dev_or_owner(None, db_user=cust) is False
