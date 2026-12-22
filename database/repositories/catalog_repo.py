from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import GoldPackage, PaymentMethod, PromoCode


class CatalogRepository:
    """Data access layer for Gold packages, payment methods, and promo codes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # --- Gold Packages ---
    async def list_packages(self, only_active: bool = True) -> list[GoldPackage]:
        stmt = select(GoldPackage)
        if only_active:
            stmt = stmt.where(GoldPackage.is_active.is_(True))
        stmt = stmt.order_by(GoldPackage.sort_order.asc(), GoldPackage.gold_amount.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_package(self, package_id: int) -> GoldPackage | None:
        result = await self.session.execute(
            select(GoldPackage).where(GoldPackage.id == package_id)
        )
        return result.scalar_one_or_none()

    async def create_package(
        self, gold_amount: int, price: int, discount_percent: int = 0, sort_order: int = 0
    ) -> GoldPackage:
        pkg = GoldPackage(
            gold_amount=gold_amount,
            price=price,
            discount_percent=max(0, min(90, discount_percent)),
            sort_order=sort_order,
            is_active=True,
        )
        self.session.add(pkg)
        await self.session.commit()
        await self.session.refresh(pkg)
        return pkg

    async def update_package_price(self, package_id: int, new_price: int) -> GoldPackage | None:
        pkg = await self.get_package(package_id)
        if not pkg:
            return None
        pkg.price = new_price
        await self.session.commit()
        await self.session.refresh(pkg)
        return pkg

    async def update_package_discount(
        self, package_id: int, discount_percent: int
    ) -> GoldPackage | None:
        pkg = await self.get_package(package_id)
        if not pkg:
            return None
        pkg.discount_percent = max(0, min(90, discount_percent))
        await self.session.commit()
        await self.session.refresh(pkg)
        return pkg

    async def toggle_package(self, package_id: int) -> GoldPackage | None:
        pkg = await self.get_package(package_id)
        if not pkg:
            return None
        pkg.is_active = not pkg.is_active
        await self.session.commit()
        await self.session.refresh(pkg)
        return pkg

    async def delete_package(self, package_id: int) -> bool:
        pkg = await self.get_package(package_id)
        if not pkg:
            return False
        await self.session.delete(pkg)
        await self.session.commit()
        return True

    # --- Payment Methods ---
    async def list_payment_methods(self, only_active: bool = True) -> list[PaymentMethod]:
        stmt = select(PaymentMethod)
        if only_active:
            stmt = stmt.where(PaymentMethod.is_active.is_(True))
        stmt = stmt.order_by(PaymentMethod.id.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_payment_method(self, method_id: int) -> PaymentMethod | None:
        result = await self.session.execute(
            select(PaymentMethod).where(PaymentMethod.id == method_id)
        )
        return result.scalar_one_or_none()

    async def create_payment_method(
        self, name: str, requisites: str, instructions: str = ""
    ) -> PaymentMethod:
        method = PaymentMethod(
            name=name.strip(),
            requisites=requisites.strip(),
            instructions=instructions.strip(),
            is_active=True,
        )
        self.session.add(method)
        await self.session.commit()
        await self.session.refresh(method)
        return method

    async def update_payment_requisites(
        self, method_id: int, requisites: str
    ) -> PaymentMethod | None:
        method = await self.get_payment_method(method_id)
        if not method:
            return None
        method.requisites = requisites.strip()
        await self.session.commit()
        await self.session.refresh(method)
        return method

    async def toggle_payment_method(self, method_id: int) -> PaymentMethod | None:
        method = await self.get_payment_method(method_id)
        if not method:
            return None
        method.is_active = not method.is_active
        await self.session.commit()
        await self.session.refresh(method)
        return method

    async def delete_payment_method(self, method_id: int) -> bool:
        method = await self.get_payment_method(method_id)
        if not method:
            return False
        await self.session.delete(method)
        await self.session.commit()
        return True

    # --- Promo Codes ---
    async def list_promos(self, only_active: bool = False) -> list[PromoCode]:
        stmt = select(PromoCode)
        if only_active:
            stmt = stmt.where(PromoCode.is_active.is_(True))
        stmt = stmt.order_by(PromoCode.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_promo_by_code(self, code: str) -> PromoCode | None:
        result = await self.session.execute(
            select(PromoCode).where(PromoCode.code == code.strip().upper())
        )
        return result.scalar_one_or_none()

    async def get_promo_by_id(self, promo_id: int) -> PromoCode | None:
        result = await self.session.execute(
            select(PromoCode).where(PromoCode.id == promo_id)
        )
        return result.scalar_one_or_none()

    async def create_promo(
        self,
        code: str,
        discount_percent: int,
        max_uses: int = 100,
        expires_at: datetime | None = None,
    ) -> PromoCode:
        promo = PromoCode(
            code=code.strip().upper(),
            discount_percent=max(1, min(90, discount_percent)),
            max_uses=max(1, max_uses),
            expires_at=expires_at,
            is_active=True,
        )
        self.session.add(promo)
        await self.session.commit()
        await self.session.refresh(promo)
        return promo

    async def increment_promo_usage(self, promo_id: int) -> None:
        promo = await self.get_promo_by_id(promo_id)
        if promo:
            promo.used_count += 1
            await self.session.commit()

    async def toggle_promo(self, promo_id: int) -> PromoCode | None:
        promo = await self.get_promo_by_id(promo_id)
        if not promo:
            return None
        promo.is_active = not promo.is_active
        await self.session.commit()
        await self.session.refresh(promo)
        return promo

    async def delete_promo(self, promo_id: int) -> bool:
        promo = await self.get_promo_by_id(promo_id)
        if not promo:
            return False
        await self.session.delete(promo)
        await self.session.commit()
        return True

    def is_promo_valid(self, promo: PromoCode | None) -> bool:
        if not promo or not promo.is_active:
            return False
        if promo.used_count >= promo.max_uses:
            return False
        if promo.expires_at is not None:
            now = datetime.now(timezone.utc)
            exp = promo.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < now:
                return False
        return True
