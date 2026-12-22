from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path


def resolve_sqlite_path(database_url: str, base_dir: Path) -> Path | None:
    """Extract local SQLite file path from SQLAlchemy URL if applicable."""
    prefix = "sqlite+aiosqlite:///"
    if not database_url.startswith(prefix):
        return None
    raw_path = database_url[len(prefix) :]
    if raw_path == ":memory:":
        return None
    path = Path(raw_path)
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    return path


def create_sqlite_backup(database_url: str, base_dir: Path, backups_dir: Path) -> Path | None:
    """Create a timestamped copy of the SQLite database file."""
    db_path = resolve_sqlite_path(database_url, base_dir)
    if db_path is None or not db_path.exists():
        return None

    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backups_dir / f"gold_shop_{stamp}.db"
    shutil.copy2(db_path, dest)
    return dest


def list_backups(backups_dir: Path) -> list[Path]:
    """List existing database backup files sorted newest first."""
    if not backups_dir.exists():
        return []
    return sorted(backups_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
