from __future__ import annotations

from pathlib import Path

import pytest

from config import Config
from database.engine import create_engine_and_session, init_db
from database.models import OrderStatus, PaymentStatus, UserRole
from database.repositories import (
    CatalogRepository,
    MiscRepository,
    OrderRepository,
    UserRepository,
)
from database.seed import seed_initial_data
from services.backup import create_sqlite_backup


@pytest.mark.asyncio
async def test_full_order_and_payment_lifecycle(tmp_path: Path) -> None:
    db_file = tmp_path / "test_shop.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    cfg = Config(
        bot_token="123456:TEST",
        owner_ids={1001},
        developer_ids={2002},
        database_url=db_url,
        base_dir=tmp_path,
        backups_dir=tmp_path / "backups",
    )

    engine, session_factory = create_engine_and_session(db_url)
    await init_db(engine)

    try:
        async with session_factory() as session:
            await seed_initial_data(session, cfg)

            user_repo = UserRepository(session)
            catalog = CatalogRepository(session)
            order_repo = OrderRepository(session)
            misc_repo = MiscRepository(session)

            owner = await user_repo.get_by_telegram_id(1001)
            dev = await user_repo.get_by_telegram_id(2002)
            assert owner is not None and owner.role == UserRole.OWNER
            assert dev is not None and dev.role == UserRole.DEVELOPER

            customer, created = await user_repo.get_or_create(
                telegram_id=3003,
                username="player1",
                full_name="Player One",
            )
            assert created is True
            assert customer.role == UserRole.CUSTOMER

            packages = await catalog.list_packages(only_active=True)
            methods = await catalog.list_payment_methods(only_active=True)
            assert len(packages) >= 5
            assert len(methods) >= 2

            promo = await catalog.create_promo("SO2TEST", discount_percent=10, max_uses=5)
            assert catalog.is_promo_valid(promo) is True

            pkg = packages[0]
            order = await order_repo.create_order(
                user_id=customer.id,
                package_id=pkg.id,
                gold_amount=pkg.gold_amount,
                standoff_id="987654321",
                base_price=pkg.effective_price,
                promo_id=promo.id,
                discount_amount=1500,
                final_price=max(0, pkg.effective_price - 1500),
            )
            assert order.order_code.startswith("GS-")
            assert order.status == OrderStatus.NEW

            await order_repo.set_payment_method(order.id, methods[0].id)
            payment = await order_repo.create_payment(
                order_id=order.id,
                user_id=customer.id,
                payment_method_id=methods[0].id,
                receipt_file_id="AgACAgIAAxkBAAI",
            )
            assert payment.status == PaymentStatus.PENDING

            await order_repo.update_status(order.id, OrderStatus.PAYMENT_REVIEW)
            await order_repo.review_payment(
                payment.id, PaymentStatus.APPROVED, reviewer_telegram_id=1001
            )
            await order_repo.update_status(order.id, OrderStatus.COMPLETED)

            stats = await order_repo.get_stats()
            assert stats["total_orders"] == 1
            assert stats["completed_orders"] == 1
            assert stats["total_gold_sold"] == pkg.gold_amount

            review = await misc_repo.create_review(customer.id, 5, "Tez va ishonchli!")
            assert review.rating == 5

        backup_path = create_sqlite_backup(db_url, tmp_path, cfg.backups_dir)
        assert backup_path is not None and backup_path.exists()
    finally:
        await engine.dispose()
