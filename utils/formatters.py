from __future__ import annotations

from datetime import datetime


def format_money(amount: int, currency: str = "so'm") -> str:
    """Format integer money amount with thousand separators."""
    return f"{amount:,}".replace(",", " ") + f" {currency}"


def format_gold(amount: int) -> str:
    """Format gold amount with thousand separators."""
    return f"{amount:,}".replace(",", " ") + " Gold"


def format_dt(dt: datetime | None) -> str:
    """Format datetime in readable YYYY-MM-DD HH:MM format."""
    if dt is None:
        return "—"
    return dt.strftime("%Y-%m-%d %H:%M")


def star_rating(rating: int) -> str:
    """Render 1-5 star rating string."""
    clamped = max(1, min(5, rating))
    return "⭐" * clamped


def escape_html(text: str | None) -> str:
    """Escape HTML special characters for Telegram HTML parse mode."""
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
