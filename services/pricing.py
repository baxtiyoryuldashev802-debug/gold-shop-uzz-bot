from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal


@dataclass(slots=True)
class PriceBreakdown:
    base_price: int
    discount_amount: int
    final_price: int


@dataclass(slots=True)
class MarketplaceCalculation:
    desired_gold: int
    listing_price: str
    commission: str
    net_received: str


def calculate_order_pricing(
    package_effective_price: int, promo_discount_percent: int = 0
) -> PriceBreakdown:
    """Calculate base, discount, and final price for an order."""
    base = max(0, package_effective_price)
    pct = max(0, min(90, promo_discount_percent))
    discount = round(base * pct / 100) if pct > 0 else 0
    final = max(0, base - discount)
    return PriceBreakdown(
        base_price=base,
        discount_amount=discount,
        final_price=final,
    )


def calculate_marketplace_listing(desired_gold: int) -> MarketplaceCalculation:
    """Calculate Standoff 2 Marketplace listing price with 20% commission and '.15' suffix."""
    gold = max(1, desired_gold)
    base_int = math.ceil(Decimal(gold) / Decimal("0.8"))
    listing = Decimal(base_int) + Decimal("0.15")
    commission = (listing * Decimal("0.20")).quantize(Decimal("0.01"))
    net = (listing - commission).quantize(Decimal("0.01"))
    return MarketplaceCalculation(
        desired_gold=gold,
        listing_price=f"{listing:.2f}",
        commission=f"{commission:.2f}",
        net_received=f"{net:.2f}",
    )
