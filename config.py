from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_id_list(raw_value: str | None) -> set[int]:
    """Parse comma-separated Telegram user IDs into a set of integers."""
    if not raw_value:
        return set()
    ids: set[int] = set()
    for part in raw_value.split(","):
        cleaned = part.strip()
        if cleaned.lstrip("-").isdigit():
            ids.add(int(cleaned))
    return ids


@dataclass(slots=True)
class Config:
    """Application configuration loaded from environment variables."""

    bot_token: str
    owner_ids: set[int] = field(default_factory=set)
    developer_ids: set[int] = field(default_factory=set)
    database_url: str = "sqlite+aiosqlite:///./gold_shop.db"
    currency: str = "so'm"
    log_level: str = "INFO"
    bot_username: str = "@gold_shop_uzz_bot"
    bot_link: str = "https://t.me/gold_shop_uzz_bot"
    base_dir: Path = BASE_DIR
    logs_dir: Path = BASE_DIR / "logs"
    backups_dir: Path = BASE_DIR / "backups"
    locales_dir: Path = BASE_DIR / "locales"

    @classmethod
    def from_env(cls) -> "Config":
        """Build Config instance from environment variables."""
        return cls(
            bot_token=os.getenv("BOT_TOKEN", "").strip(),
            owner_ids=_parse_id_list(os.getenv("OWNER_IDS")),
            developer_ids=_parse_id_list(os.getenv("DEVELOPER_IDS")),
            database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./gold_shop.db").strip(),
            currency=os.getenv("CURRENCY", "so'm").strip(),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        )

    def ensure_directories(self) -> None:
        """Ensure runtime directories exist."""
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)


config = Config.from_env()
