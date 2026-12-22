from services.pricing import calculate_marketplace_listing, calculate_order_pricing
from utils.formatters import format_gold, format_money
from utils.validators import (
    is_valid_promo_code,
    is_valid_standoff_id,
    normalize_promo_code,
    parse_positive_int,
    parse_price_int,
)


def test_standoff_id_validation() -> None:
    assert is_valid_standoff_id("123456") is True
    assert is_valid_standoff_id("123456789012345") is True
    assert is_valid_standoff_id("12345") is False
    assert is_valid_standoff_id("abc12345") is False
    assert is_valid_standoff_id("") is False


def test_promo_code_validation_and_normalization() -> None:
    assert normalize_promo_code("  gold2026 ") == "GOLD2026"
    assert is_valid_promo_code("GOLD2026") is True
    assert is_valid_promo_code("SO2_10") is True
    assert is_valid_promo_code("ab") is False
    assert is_valid_promo_code("invalid code!") is False


def test_pricing_calculation() -> None:
    p1 = calculate_order_pricing(100000, 0)
    assert p1.base_price == 100000
    assert p1.discount_amount == 0
    assert p1.final_price == 100000

    p2 = calculate_order_pricing(100000, 15)
    assert p2.base_price == 100000
    assert p2.discount_amount == 15000
    assert p2.final_price == 85000


def test_formatters_and_parsers() -> None:
    assert format_gold(1000) == "1 000 Gold"
    assert format_money(140000, "so'm") == "140 000 so'm"
    assert parse_positive_int("15 000") == 15000
    assert parse_positive_int("0") is None
    assert parse_positive_int("-5") is None

    assert parse_price_int("15000") == 15000
    assert parse_price_int("15 000") == 15000
    assert parse_price_int("15.000") == 15000
    assert parse_price_int("1.500.000 so'm") == 1500000
    assert parse_price_int("0") == 0
    assert parse_price_int("-10") is None


def test_marketplace_commission_calculator() -> None:
    expected = {
        100: "125.15",
        200: "250.15",
        300: "375.15",
        400: "500.15",
        500: "625.15",
        600: "750.15",
        700: "875.15",
        800: "1000.15",
        900: "1125.15",
        1000: "1250.15",
    }
    for gold, listing_str in expected.items():
        res = calculate_marketplace_listing(gold)
        assert res.listing_price == listing_str
        assert float(res.net_received) >= gold

    res_300 = calculate_marketplace_listing(300)
    assert res_300.commission == "75.03"
    assert res_300.net_received == "300.12"

    # Arbitrary custom amount
    res_150 = calculate_marketplace_listing(150)
    assert res_150.listing_price == "188.15"
    assert float(res_150.net_received) >= 150
