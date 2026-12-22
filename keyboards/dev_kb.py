from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def dev_main_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🩺 Tizim holati", callback_data="dev:health"),
                InlineKeyboardButton(text="📜 Xatoliklar jurnali", callback_data="dev:logs"),
            ],
            [
                InlineKeyboardButton(text="🔍 Texnik diagnostika", callback_data="dev:diag"),
                InlineKeyboardButton(text="💾 DB zaxiralash", callback_data="dev:backup"),
            ],
            [
                InlineKeyboardButton(text="⚙️ Konfiguratsiya", callback_data="dev:config"),
                InlineKeyboardButton(text="🧪 Funksiyani sinash", callback_data="dev:test"),
            ],
        ]
    )


def dev_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="dev:home")]]
    )


def dev_config_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Sozlamani yangilash", callback_data="dev:cfg_edit")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="dev:home")],
        ]
    )
