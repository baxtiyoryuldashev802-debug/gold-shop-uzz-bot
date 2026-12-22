from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from database.models import GoldPackage, Order, PaymentMethod, UserRole
from services.i18n import Translator
from utils.formatters import format_gold, format_money


def main_menu_kb(
    translator: Translator,
    lang: str,
    role: UserRole,
    show_dev: bool = False,
) -> ReplyKeyboardMarkup:
    """Build main reply keyboard with customer menu and optional admin/dev button."""
    rows: list[list[KeyboardButton]] = [
        [
            KeyboardButton(text=translator.get(lang, "menu_buy_gold")),
            KeyboardButton(text=translator.get(lang, "menu_prices")),
        ],
        [
            KeyboardButton(text=translator.get(lang, "menu_my_orders")),
            KeyboardButton(text=translator.get(lang, "menu_payment_methods")),
        ],
        [
            KeyboardButton(text=translator.get(lang, "menu_reviews")),
            KeyboardButton(text=translator.get(lang, "menu_calculator")),
        ],
        [
            KeyboardButton(text=translator.get(lang, "menu_support")),
            KeyboardButton(text=translator.get(lang, "menu_language")),
        ],
    ]
    admin_row: list[KeyboardButton] = []
    if role == UserRole.OWNER:
        admin_row.append(KeyboardButton(text=translator.get(lang, "menu_owner_panel")))
    if role == UserRole.DEVELOPER or show_dev:
        admin_row.append(KeyboardButton(text=translator.get(lang, "menu_dev_panel")))
    if admin_row:
        rows.append(admin_row)

    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def language_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🇺🇿 O‘zbek", callback_data="lang:uz"),
                InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
                InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
            ]
        ]
    )


def packages_inline_kb(
    packages: list[GoldPackage], currency: str, translator: Translator, lang: str
) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    for pkg in packages:
        price_str = format_money(pkg.effective_price, currency)
        discount_tag = f" (-{pkg.discount_percent}%)" if pkg.discount_percent > 0 else ""
        label = f"💎 {format_gold(pkg.gold_amount)} — {price_str}{discount_tag}"
        buttons.append(
            [InlineKeyboardButton(text=label, callback_data=f"buy_pkg:{pkg.id}")]
        )
    buttons.append(
        [
            InlineKeyboardButton(
                text=translator.get(lang, "btn_custom_gold"),
                callback_data="buy_custom_gold",
            )
        ]
    )
    buttons.append(
        [
            InlineKeyboardButton(
                text=translator.get(lang, "btn_cancel"), callback_data="buy_cancel"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def skip_promo_inline_kb(translator: Translator, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_skip_promo"),
                    callback_data="buy_skip_promo",
                )
            ],
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_cancel"),
                    callback_data="buy_cancel",
                )
            ],
        ]
    )


def confirm_order_inline_kb(translator: Translator, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_confirm"),
                    callback_data="buy_confirm",
                ),
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_cancel"),
                    callback_data="buy_cancel",
                ),
            ]
        ]
    )


def payment_methods_inline_kb(
    methods: list[PaymentMethod], order_id: int, translator: Translator, lang: str
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=method.name,
                callback_data=f"pay_method:{order_id}:{method.id}",
            )
        ]
        for method in methods
    ]
    rows.append(
        [
            InlineKeyboardButton(
                text=translator.get(lang, "btn_cancel"),
                callback_data=f"order_cancel:{order_id}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def orders_list_inline_kb(
    orders: list[Order], translator: Translator, lang: str
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for order in orders:
        status_txt = translator.status_label(lang, order.status)
        label = f"{order.order_code} | {format_gold(order.gold_amount)} | {status_txt}"
        rows.append(
            [InlineKeyboardButton(text=label, callback_data=f"my_order:{order.id}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_detail_inline_kb(
    order: Order, translator: Translator, lang: str
) -> InlineKeyboardMarkup:
    from database.models import OrderStatus

    rows: list[list[InlineKeyboardButton]] = []
    if order.status in (OrderStatus.NEW, OrderStatus.AWAITING_PAYMENT):
        rows.append(
            [
                InlineKeyboardButton(
                    text="💳 To‘lov qilish / Chek yuborish",
                    callback_data=f"pay_resume:{order.id}",
                )
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_cancel"),
                    callback_data=f"order_cancel:{order.id}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=translator.get(lang, "btn_back"),
                callback_data="my_orders_back",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reviews_inline_kb(translator: Translator, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_reviews_channel"),
                    url="https://t.me/odziff",
                )
            ],
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_leave_review"),
                    callback_data="leave_review",
                )
            ],
        ]
    )


def rating_inline_kb(translator: Translator, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=f"{i} ⭐", callback_data=f"rate:{i}")
                for i in range(1, 6)
            ],
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_cancel"),
                    callback_data="review_cancel",
                )
            ],
        ]
    )


REVIEW_PRESETS = (
    "@raynn15 halol🍃",
    "@raynn15 tez va ishonchli💯",
    "@raynn15 arzon va sifatli🤩",
)


def review_presets_inline_kb(translator: Translator, lang: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=text, callback_data=f"rev_preset:{idx}")]
        for idx, text in enumerate(REVIEW_PRESETS)
    ]
    rows.append(
        [
            InlineKeyboardButton(
                text=translator.get(lang, "btn_review_custom"),
                callback_data="rev_custom",
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=translator.get(lang, "btn_cancel"),
                callback_data="review_cancel",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def calculator_inline_kb(translator: Translator, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="100 Gold", callback_data="calc:100"),
                InlineKeyboardButton(text="300 Gold", callback_data="calc:300"),
            ],
            [
                InlineKeyboardButton(text="500 Gold", callback_data="calc:500"),
                InlineKeyboardButton(text="1000 Gold", callback_data="calc:1000"),
            ],
            [
                InlineKeyboardButton(
                    text=translator.get(lang, "btn_cancel"),
                    callback_data="calc_close",
                )
            ],
        ]
    )
