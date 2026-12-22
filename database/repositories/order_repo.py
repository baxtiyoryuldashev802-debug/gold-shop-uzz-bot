from __future__ import annotations

import secrets
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.models import Order, OrderStatus, Payment, PaymentStatus


def generate_order_code() -> str:
    """Generate a unique human-friendly order identifier (e.g., GS-8F4A21)."""
    return f"GS-{secrets.token_hex(3).upper()}"


class OrderRepository:
    """Data access layer for Orders and Payments."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_order(
        self,
        user_id: int,
        package_id: int | None,
        gold_amount: int,
        standoff_id: str,
        base_price: int,
        promo_id: int | None,
        discount_amount: int,
        final_price: int,
        status: OrderStatus = OrderStatus.NEW,
    ) -> Order:
        order_code = generate_order_code()
        while await self.get_by_code(order_code) is not None:
            order_code = generate_order_code()

        order = Order(
            order_code=order_code,
            user_id=user_id,
            package_id=package_id,
            gold_amount=gold_amount,
            standoff_id=standoff_id,
            base_price=base_price,
            promo_id=promo_id,
            discount_amount=discount_amount,
            final_price=final_price,
            status=status,
        )
        self.session.add(order)
        await self.session.commit()
        await self.session.refresh(order)
        return order

    async def get_by_id(self, order_id: int) -> Order | None:
        result = await self.session.execute(
            select(Order)
            .options(
                selectinload(Order.user),
                selectinload(Order.payment_method),
                selectinload(Order.payments),
            )
            .where(Order.id == order_id)
        )
        return result.scalar_one_or_none()

    async def get_by_code(self, order_code: str) -> Order | None:
        result = await self.session.execute(
            select(Order)
            .options(
                selectinload(Order.user),
                selectinload(Order.payment_method),
                selectinload(Order.payments),
            )
            .where(Order.order_code == order_code.strip().upper())
        )
        return result.scalar_one_or_none()

    async def list_user_orders(self, user_id: int, limit: int = 15) -> list[Order]:
        result = await self.session.execute(
            select(Order)
            .options(selectinload(Order.payment_method))
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_orders(
        self,
        status: OrderStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Order]:
        stmt = select(Order).options(
            selectinload(Order.user),
            selectinload(Order.payment_method),
        )
        if status is not None:
            stmt = stmt.where(Order.status == status)
        stmt = stmt.order_by(Order.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def set_payment_method(self, order_id: int, payment_method_id: int) -> Order | None:
        order = await self.get_by_id(order_id)
        if not order:
            return None
        order.payment_method_id = payment_method_id
        order.status = OrderStatus.AWAITING_PAYMENT
        await self.session.commit()
        return await self.get_by_id(order_id)

    async def update_status(
        self, order_id: int, status: OrderStatus, admin_note: str | None = None
    ) -> Order | None:
        order = await self.get_by_id(order_id)
        if not order:
            return None
        order.status = status
        if admin_note is not None:
            order.admin_note = admin_note
        await self.session.commit()
        return await self.get_by_id(order_id)

    # --- Payments ---
    async def create_payment(
        self,
        order_id: int,
        user_id: int,
        payment_method_id: int | None,
        receipt_file_id: str,
    ) -> Payment:
        payment = Payment(
            order_id=order_id,
            user_id=user_id,
            payment_method_id=payment_method_id,
            receipt_file_id=receipt_file_id,
            status=PaymentStatus.PENDING,
        )
        self.session.add(payment)
        await self.session.commit()
        await self.session.refresh(payment)
        return payment

    async def get_payment(self, payment_id: int) -> Payment | None:
        result = await self.session.execute(
            select(Payment)
            .options(selectinload(Payment.order), selectinload(Payment.user), selectinload(Payment.payment_method))
            .where(Payment.id == payment_id)
        )
        return result.scalar_one_or_none()

    async def list_pending_payments(self, limit: int = 20) -> list[Payment]:
        result = await self.session.execute(
            select(Payment)
            .options(selectinload(Payment.order), selectinload(Payment.user), selectinload(Payment.payment_method))
            .where(Payment.status == PaymentStatus.PENDING)
            .order_by(Payment.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_recent_payments(self, limit: int = 20) -> list[Payment]:
        result = await self.session.execute(
            select(Payment)
            .options(selectinload(Payment.order), selectinload(Payment.user), selectinload(Payment.payment_method))
            .order_by(Payment.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def review_payment(
        self,
        payment_id: int,
        status: PaymentStatus,
        reviewer_telegram_id: int,
        reject_reason: str | None = None,
    ) -> Payment | None:
        payment = await self.get_payment(payment_id)
        if not payment:
            return None
        payment.status = status
        payment.reviewed_by = reviewer_telegram_id
        payment.reviewed_at = datetime.now(timezone.utc)
        payment.reject_reason = reject_reason
        await self.session.commit()
        await self.session.refresh(payment)
        return payment

    # --- Statistics ---
    async def get_stats(self) -> dict[str, int]:
        total_orders = int(
            (await self.session.execute(select(func.count(Order.id)))).scalar_one()
        )
        completed_orders = int(
            (
                await self.session.execute(
                    select(func.count(Order.id)).where(Order.status == OrderStatus.COMPLETED)
                )
            ).scalar_one()
        )
        pending_orders = int(
            (
                await self.session.execute(
                    select(func.count(Order.id)).where(
                        Order.status.in_(
                            [
                                OrderStatus.NEW,
                                OrderStatus.AWAITING_PAYMENT,
                                OrderStatus.PAYMENT_REVIEW,
                                OrderStatus.PAYMENT_APPROVED,
                                OrderStatus.IN_PROGRESS,
                            ]
                        )
                    )
                )
            ).scalar_one()
        )
        total_revenue = int(
            (
                await self.session.execute(
                    select(func.coalesce(func.sum(Order.final_price), 0)).where(
                        Order.status == OrderStatus.COMPLETED
                    )
                )
            ).scalar_one()
        )
        total_gold_sold = int(
            (
                await self.session.execute(
                    select(func.coalesce(func.sum(Order.gold_amount), 0)).where(
                        Order.status == OrderStatus.COMPLETED
                    )
                )
            ).scalar_one()
        )
        pending_payments = int(
            (
                await self.session.execute(
                    select(func.count(Payment.id)).where(Payment.status == PaymentStatus.PENDING)
                )
            ).scalar_one()
        )
        return {
            "total_orders": total_orders,
            "completed_orders": completed_orders,
            "pending_orders": pending_orders,
            "total_revenue": total_revenue,
            "total_gold_sold": total_gold_sold,
            "pending_payments": pending_payments,
        }
