from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from database.models import OrderStatus

SUPPORTED_LANGUAGES = ("uz", "ru", "en")


class Translator:
    """Simple JSON-backed i18n translator for uz/ru/en."""

    def __init__(self, locales_dir: Path) -> None:
        self._translations: dict[str, dict[str, str]] = {}
        for lang in SUPPORTED_LANGUAGES:
            file_path = locales_dir / f"{lang}.json"
            if file_path.exists():
                self._translations[lang] = json.loads(
                    file_path.read_text(encoding="utf-8")
                )
            else:
                self._translations[lang] = {}

    def get(self, lang: str, key: str, **kwargs: Any) -> str:
        """Translate key in requested language with fallback to 'uz' and key name."""
        selected = lang if lang in self._translations else "uz"
        template = self._translations[selected].get(
            key, self._translations["uz"].get(key, key)
        )
        if kwargs:
            return template.format(**kwargs)
        return template

    def status_label(self, lang: str, status: OrderStatus) -> str:
        """Return localized human-readable order status label."""
        return self.get(lang, f"status_{status.value}")

    def all_labels_for_key(self, key: str) -> set[str]:
        """Return all localized variants of a menu button key for router filtering."""
        return {
            self._translations[lang][key]
            for lang in SUPPORTED_LANGUAGES
            if key in self._translations[lang]
        }
