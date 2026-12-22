from __future__ import annotations

import re

STANDOFF_ID_PATTERN = re.compile(r"^\d{6,15}$")
PROMO_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{3,24}$")


def is_valid_standoff_id(value: str) -> bool:
    """Validate Standoff 2 numeric player ID (6 to 15 digits)."""
    return bool(STANDOFF_ID_PATTERN.match(value.strip()))


def normalize_promo_code(value: str) -> str:
    """Normalize a promo code string to uppercase stripped form."""
    return value.strip().upper()


def is_valid_promo_code(value: str) -> bool:
    """Validate promo code format (3-24 uppercase alphanumeric, underscore, or hyphen)."""
    return bool(PROMO_CODE_PATTERN.match(normalize_promo_code(value)))


def parse_positive_int(value: str) -> int | None:
    """Parse a positive integer from user input, returning None if invalid."""
    cleaned = value.strip().replace(" ", "").replace(",", "")
    if not cleaned.isdigit():
        return None
    parsed = int(cleaned)
    return parsed if parsed > 0 else None


def parse_non_negative_int(value: str) -> int | None:
    """Parse a non-negative integer from user input, returning None if invalid."""
    cleaned = value.strip().replace(" ", "").replace(",", "")
    if not cleaned.isdigit():
        return None
    return int(cleaned)


def parse_price_int(value: str) -> int | None:
    """Parse flexible price input (e.g. '15000', '15 000', '15.000', '15000 so\\'m', '12.5')."""
    text = value.strip().lower()
    for suffix in ("so'm", "so‘m", "som", "sum", "uzs", "rub", "usd", "$"):
        text = text.replace(suffix, "")
    text = text.strip().replace(" ", "").replace("_", "").replace("'", "")
    if not text:
        return None

    # Handle thousand-separated dots like 15.000 or 1.500.000
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", text):
        return int(text.replace(".", ""))
    if re.fullmatch(r"\d{1,3}(,\d{3})+", text):
        return int(text.replace(",", ""))

    text = text.replace(",", ".")
    if re.fullmatch(r"\d+(\.\d+)?", text):
        parsed = round(float(text))
        return parsed if parsed >= 0 else None
    return None
