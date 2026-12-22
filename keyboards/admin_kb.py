from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import (
    GoldPackage,
    Order,
    OrderStatus,
    Payment,
    PaymentMethod,
    PromoCode,
    Review,
    User,
    UserRole,
)
from utils.formatters import format_gold, format_money


def owner_main_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Boshqaruv paneli", callback_data="own:dashboard"),
                InlineKeyboardButton(text="📦 Buyurtmalar", callback_data="own:orders"),
            ],
            [
                InlineKeyboardButton(text="💰 Mahsulotlar va narxlar", callback_data="own:products"),
                InlineKeyboardButton(text="👥 Mijozlar", callback_data="own:customers"),
            ],
            [
                InlineKeyboardButton(text="💳 To‘lovlar", callback_data="own:payments"),
                InlineKeyboardButton(text="⭐ Fikrlar", callback_data="own:reviews"),
            ],
            [
                InlineKeyboardButton(text="📈 Statistika", callback_data="own:stats"),
                InlineKeyboardButton(text="👨‍💻 Administratorlar", callback_data="own:admins"),
            ],
            [
                InlineKeyboardButton(text="⚙️ Bot sozlamalari", callback_data="own:settings"),
            ],
        ]
    )


def owner_back_kb(target: str = "own:home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data=target)]]
    )


def payment_review_inline_kb(payment_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Tasdiqlash", callback_data=f"own:pay_ok:{payment_id}"
                ),
                InlineKeyboardButton(
                    text="❌ Rad etish", callback_data=f"own:pay_no:{payment_id}"
                ),
            ]
        ]
    )


def order_fulfill_inline_kb(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Sotib oldim (Tasdiqlash rasmini yuborish)",
                    callback_data=f"own:fulfill:{order_id}",
                )
            ]
        ]
    )


def owner_orders_filter_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔍 Tekshiruvda", callback_data="own:ord_list:payment_review"),
                InlineKeyboardButton(text="⚡ Bajarilmoqda", callback_data="own:ord_list:in_progress"),
            ],
            [
                InlineKeyboardButton(text="✅ Tasdiqlangan", callback_data="own:ord_list:payment_approved"),
                InlineKeyboardButton(text="🎉 Bajarildi", callback_data="own:ord_list:completed"),
            ],
            [
                InlineKeyboardButton(text="📋 Barchasi", callback_data="own:ord_list:all"),
            ],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")],
        ]
    )


def owner_orders_list_kb(orders: list[Order]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{o.order_code} | {format_gold(o.gold_amount)} | {o.status.value}",
                callback_data=f"own:ord_view:{o.id}",
            )
        ]
        for o in orders
    ]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:orders")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_order_actions_kb(order: Order) -> InlineKeyboardMarkup:
    statuses = [
        ("🔍 Tekshirilmoqda", OrderStatus.PAYMENT_REVIEW.value),
        ("✅ Tasdiqlandi", OrderStatus.PAYMENT_APPROVED.value),
        ("⚡ Bajarilmoqda", OrderStatus.IN_PROGRESS.value),
        ("🎉 Bajarildi", OrderStatus.COMPLETED.value),
        ("❌ Rad etildi", OrderStatus.REJECTED.value),
        ("🚫 Bekor qilindi", OrderStatus.CANCELLED.value),
    ]
    rows = [
        [
            InlineKeyboardButton(
                text=label,
                callback_data=f"own:ord_st:{order.id}:{st}",
            )
        ]
        for label, st in statuses
    ]
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:orders")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_products_kb(packages: list[GoldPackage], currency: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ Yangi paket qo‘shish", callback_data="own:pkg_add")]
    ]
    for pkg in packages:
        state_icon = "🟢" if pkg.is_active else "🔴"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{state_icon} {format_gold(pkg.gold_amount)} — {format_money(pkg.effective_price, currency)}",
                    callback_data=f"own:pkg_view:{pkg.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_package_detail_kb(pkg: GoldPackage) -> InlineKeyboardMarkup:
    toggle_label = "🔴 Nofaol qilish" if pkg.is_active else "🟢 Faollashtirish"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Narxni o‘zgartirish", callback_data=f"own:pkg_price:{pkg.id}")],
            [InlineKeyboardButton(text=toggle_label, callback_data=f"own:pkg_toggle:{pkg.id}")],
            [InlineKeyboardButton(text="🗑 O‘chirish", callback_data=f"own:pkg_del:{pkg.id}")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:products")],
        ]
    )


def owner_payments_menu_kb(pending: list[Payment]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="💳 To‘lov usullarini boshqarish", callback_data="own:pm_list")]
    ]
    for p in pending:
        code = p.order.order_code if p.order else f"#{p.order_id}"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🧾 Chek #{p.id} ({code})",
                    callback_data=f"own:pay_view:{p.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_pm_list_kb(methods: list[PaymentMethod]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ To‘lov usuli qo‘shish", callback_data="own:pm_add")]
    ]
    for m in methods:
        icon = "🟢" if m.is_active else "🔴"
        rows.append(
            [InlineKeyboardButton(text=f"{icon} {m.name}", callback_data=f"own:pm_view:{m.id}")]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:payments")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_pm_detail_kb(method: PaymentMethod) -> InlineKeyboardMarkup:
    toggle_label = "🔴 Nofaol qilish" if method.is_active else "🟢 Faollashtirish"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Rekvizitni o‘zgartirish", callback_data=f"own:pm_edit:{method.id}")],
            [InlineKeyboardButton(text=toggle_label, callback_data=f"own:pm_toggle:{method.id}")],
            [InlineKeyboardButton(text="🗑 O‘chirish", callback_data=f"own:pm_del:{method.id}")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:pm_list")],
        ]
    )


def owner_promos_kb(promos: list[PromoCode]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ Promokod yaratish", callback_data="own:promo_add")]
    ]
    for p in promos:
        icon = "🟢" if p.is_active else "🔴"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} {p.code} (-{p.discount_percent}%) [{p.used_count}/{p.max_uses}]",
                    callback_data=f"own:promo_toggle:{p.id}",
                ),
                InlineKeyboardButton(text="🗑", callback_data=f"own:promo_del:{p.id}"),
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_customers_kb(customers: list[User]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for c in customers:
        icon = "⛔" if c.is_banned else "👤"
        action_txt = "Bandan ochish" if c.is_banned else "Ban"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} {c.full_name} ({c.telegram_id})",
                    callback_data=f"own:cust_noop:{c.telegram_id}",
                ),
                InlineKeyboardButton(
                    text=action_txt,
                    callback_data=f"own:cust_ban:{c.telegram_id}",
                ),
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_reviews_kb(reviews: list[Review]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for r in reviews:
        icon = "🟢" if r.is_approved else "🙈"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} #{r.id} ({r.rating}⭐)",
                    callback_data=f"own:rev_toggle:{r.id}",
                ),
                InlineKeyboardButton(text="🗑", callback_data=f"own:rev_del:{r.id}"),
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_admins_kb(admins: list[User]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ Developer qo‘shish", callback_data="own:adm_add_dev")]
    ]
    for adm in admins:
        role_badge = "👑 Owner" if adm.role == UserRole.OWNER else "🛠 Dev"
        row = [
            InlineKeyboardButton(
                text=f"{role_badge} | {adm.full_name} ({adm.telegram_id})",
                callback_data=f"own:adm_noop:{adm.telegram_id}",
            )
        ]
        if adm.role == UserRole.DEVELOPER:
            row.append(
                InlineKeyboardButton(
                    text="🗑 Olib tashlash",
                    callback_data=f"own:adm_rem:{adm.telegram_id}",
                )
            )
        rows.append(row)
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def owner_settings_kb(maintenance_mode: str) -> InlineKeyboardMarkup:
    m_label = "🔴 Texnik rejim: YOQILGAN" if maintenance_mode == "on" else "🟢 Texnik rejim: O‘CHIRILGAN"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=m_label, callback_data="own:set_maint")],
            [InlineKeyboardButton(text="💎 1 Gold narxini o‘zgartirish", callback_data="own:set_unit_price")],
            [InlineKeyboardButton(text="💬 Yordam kontaktini o‘zgartirish", callback_data="own:set_support")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="own:home")],
        ]
    )
