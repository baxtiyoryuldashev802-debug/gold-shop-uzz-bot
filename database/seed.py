from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import UserRole
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.misc_repo import MiscRepository
from database.repositories.user_repo import UserRepository

DEFAULT_PACKAGES = [
    (100, 11500, 0, 1),
    (200, 23000, 0, 2),
    (300, 34500, 0, 3),
    (400, 46000, 0, 4),
    (500, 57500, 0, 5),
    (600, 69000, 0, 6),
    (700, 80500, 0, 7),
    (800, 92000, 0, 8),
    (900, 103500, 0, 9),
    (1000, 115000, 0, 10),
]

DEFAULT_PAYMENT_METHODS = [
    (
        "💳 Uzcard / Humo",
        "8600 0000 0000 0000 (Owner tomonidan sozlanadi)",
        "To‘lovni amalga oshiring va chek rasmini botga yuboring.",
    ),
    (
        "💎 Click / Payme",
        "9860 0000 0000 0000 (Owner tomonidan sozlanadi)",
        "O‘tkazma izohiga buyurtma raqamini yozing va chekni yuboring.",
    ),
]

DEFAULT_SETTINGS = {
    "support_contact": "@gold_shop_admin",
    "maintenance_mode": "off",
    "welcome_note": "Standoff 2 Gold do‘koniga xush kelibsiz!",
    "min_gold_order": "100",
    "gold_unit_price": "115",
}


async def seed_initial_data(session: AsyncSession, cfg: Config) -> None:
    """Seed initial packages, payment methods, settings, and sync configured Owners/Developers."""
    user_repo = UserRepository(session)
    catalog_repo = CatalogRepository(session)
    misc_repo = MiscRepository(session)

    for owner_id in cfg.owner_ids:
        user, _ = await user_repo.get_or_create(
            telegram_id=owner_id,
            username=None,
            full_name="Owner",
            default_role=UserRole.OWNER,
        )
        if user.role != UserRole.OWNER:
            await user_repo.set_role(owner_id, UserRole.OWNER)

    for dev_id in cfg.developer_ids:
        if dev_id in cfg.owner_ids:
            continue
        user, _ = await user_repo.get_or_create(
            telegram_id=dev_id,
            username=None,
            full_name="Developer",
            default_role=UserRole.DEVELOPER,
        )
        if user.role == UserRole.CUSTOMER:
            await user_repo.set_role(dev_id, UserRole.DEVELOPER)

    existing_packages = await catalog_repo.list_packages(only_active=False)
    if not existing_packages:
        for gold_amount, price, discount, order in DEFAULT_PACKAGES:
            await catalog_repo.create_package(gold_amount, price, discount, order)

    existing_methods = await catalog_repo.list_payment_methods(only_active=False)
    if not existing_methods:
        for name, requisites, instructions in DEFAULT_PAYMENT_METHODS:
            await catalog_repo.create_payment_method(name, requisites, instructions)

    for key, default_val in DEFAULT_SETTINGS.items():
        current = await misc_repo.get_setting(key, default="")
        if not current:
            await misc_repo.set_setting(key, default_val)
