from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import Order, OrderStatus, Payment, User
from services.i18n import Translator
from services.pricing import calculate_marketplace_listing
from utils.formatters import escape_html, format_gold, format_money

logger = logging.getLogger(__name__)


async def notify_order_status(
    bot: Bot,
    translator: Translator,
    order: Order,
    customer: User,
    extra_note: str | None = None,
) -> None:
    """Send automatic status update notification to the customer."""
    status_text = translator.status_label(customer.language, order.status)
    text = translator.get(
        customer.language,
        "order_status_changed",
        order_code=order.order_code,
        gold=format_gold(order.gold_amount),
        status=status_text,
    )
    reply_markup: InlineKeyboardMarkup | None = None
    if order.status == OrderStatus.PAYMENT_APPROVED:
        calc = calculate_marketplace_listing(order.gold_amount)
        text += "\n\n" + translator.get(
            customer.language,
            "payment_approved_rynok",
            listing_price=calc.listing_price,
            gold=format_gold(order.gold_amount),
        )
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=translator.get(customer.language, "btn_upload_skin"),
                        callback_data=f"skin_upload:{order.id}",
                    )
                ]
            ]
        )
    if extra_note:
        text += f"\n💬 {escape_html(extra_note)}"

    try:
        await bot.send_message(
            chat_id=customer.telegram_id,
            text=text,
            reply_markup=reply_markup,
            parse_mode="HTML",
        )
    except Exception as exc:
        logger.warning(
            "Failed to notify customer %s about order %s: %s",
            customer.telegram_id,
            order.order_code,
            exc,
        )


async def notify_owners_new_payment(
    bot: Bot,
    owner_telegram_ids: list[int],
    order: Order,
    payment: Payment,
    customer: User,
    currency: str = "so'm",
) -> None:
    """Send new payment receipt photo to all Owners for manual verification."""
    from keyboards.admin_kb import payment_review_inline_kb

    username_part = f"@{customer.username}" if customer.username else "yo‘q"
    caption = (
        f"💳 <b>Yangi to‘lov cheki!</b>\n\n"
        f"🆔 Buyurtma: <code>{order.order_code}</code>\n"
        f"👤 Mijoz: {escape_html(customer.full_name)} ({username_part})\n"
        f"🪪 Telegram ID: <code>{customer.telegram_id}</code>\n"
        f"💎 Gold: <b>{format_gold(order.gold_amount)}</b>\n"
        f"🎯 Standoff 2 ID: <code>{order.standoff_id}</code>\n"
        f"💵 Summa: <b>{format_money(order.final_price, currency)}</b>"
    )
    kb = payment_review_inline_kb(payment.id)

    for owner_id in owner_telegram_ids:
        try:
            await bot.send_photo(
                chat_id=owner_id,
                photo=payment.receipt_file_id,
                caption=caption,
                reply_markup=kb,
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to send payment alert to owner %s: %s", owner_id, exc)


async def notify_owners_skin_photo(
    bot: Bot,
    owner_telegram_ids: list[int],
    order: Order,
    customer: User,
    skin_file_id: str,
) -> None:
    """Send customer's listed Marketplace skin photo to all Owners for fulfillment."""
    from keyboards.admin_kb import order_fulfill_inline_kb

    calc = calculate_marketplace_listing(order.gold_amount)
    username_part = f"@{customer.username}" if customer.username else "yo‘q"
    caption = (
        f"📸 <b>Mijoz Rynok’ka skin qo‘ydi!</b>\n\n"
        f"🆔 Buyurtma: <code>{order.order_code}</code>\n"
        f"👤 Mijoz: {escape_html(customer.full_name)} ({username_part})\n"
        f"🪪 Telegram ID: <code>{customer.telegram_id}</code>\n"
        f"💎 Gold: <b>{format_gold(order.gold_amount)}</b>\n"
        f"🏷 Rynok narxi: <code>{calc.listing_price} Gold</code>\n\n"
        "Skinni sotib olgach, pastdagi tugmani bosib tasdiqlovchi rasmni yuboring:"
    )
    kb = order_fulfill_inline_kb(order.id)

    for owner_id in owner_telegram_ids:
        try:
            await bot.send_photo(
                chat_id=owner_id,
                photo=skin_file_id,
                caption=caption,
                reply_markup=kb,
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to send skin photo to owner %s: %s", owner_id, exc)
