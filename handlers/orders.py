from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import OrderStatus, User
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.order_repo import OrderRepository
from keyboards.customer_kb import (
    order_detail_inline_kb,
    orders_list_inline_kb,
    payment_methods_inline_kb,
)
from middlewares.filters import MenuButtonFilter
from services.i18n import Translator
from utils.formatters import escape_html, format_dt, format_gold, format_money

router = Router(name="orders")


@router.message(MenuButtonFilter("menu_my_orders"))
async def show_my_orders(
    message: Message,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    order_repo = OrderRepository(session)
    orders = await order_repo.list_user_orders(db_user.id, limit=15)
    if not orders:
        await message.answer(translator.get(lang, "orders_empty"), parse_mode="HTML")
        return

    await message.answer(
        translator.get(lang, "orders_header"),
        reply_markup=orders_list_inline_kb(orders, translator, lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "my_orders_back")
async def cb_my_orders_back(
    callback: CallbackQuery,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    order_repo = OrderRepository(session)
    orders = await order_repo.list_user_orders(db_user.id, limit=15)
    if not orders:
        await callback.message.edit_text(
            translator.get(lang, "orders_empty"), parse_mode="HTML"
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        translator.get(lang, "orders_header"),
        reply_markup=orders_list_inline_kb(orders, translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("my_order:"))
async def cb_my_order_detail(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    order_id = int(callback.data.split(":", 1)[1])
    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(order_id)
    if not order or order.user_id != db_user.id:
        await callback.answer("⚠️ Buyurtma topilmadi.", show_alert=True)
        return

    status_txt = translator.status_label(lang, order.status)
    method_name = order.payment_method.name if order.payment_method else "—"
    text = (
        f"📦 <b>Buyurtma:</b> <code>{order.order_code}</code>\n"
        f"💎 <b>Gold:</b> {format_gold(order.gold_amount)}\n"
        f"🎯 <b>Standoff 2 ID:</b> <code>{escape_html(order.standoff_id)}</code>\n"
        f"💵 <b>To‘lov summasi:</b> {format_money(order.final_price, cfg.currency)}\n"
        f"💳 <b>To‘lov usuli:</b> {escape_html(method_name)}\n"
        f"📌 <b>Holat:</b> {status_txt}\n"
        f"🕒 <b>Sana:</b> {format_dt(order.created_at)}"
    )
    if order.admin_note:
        text += f"\n💬 <b>Izoh:</b> {escape_html(order.admin_note)}"

    await callback.message.edit_text(
        text,
        reply_markup=order_detail_inline_kb(order, translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pay_resume:"))
async def cb_pay_resume(
    callback: CallbackQuery,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    order_id = int(callback.data.split(":", 1)[1])
    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(order_id)
    if not order or order.user_id != db_user.id:
        await callback.answer("⚠️ Buyurtma topilmadi.", show_alert=True)
        return

    if order.status not in (OrderStatus.NEW, OrderStatus.AWAITING_PAYMENT):
        await callback.answer("⚠️ Bu buyurtma uchun to‘lov allaqachon yuborilgan.", show_alert=True)
        return

    catalog = CatalogRepository(session)
    methods = await catalog.list_payment_methods(only_active=True)
    if not methods:
        await callback.answer(translator.get(lang, "payment_methods_empty"), show_alert=True)
        return

    await callback.message.edit_text(
        translator.get(lang, "order_created_choose_payment", order_code=order.order_code),
        reply_markup=payment_methods_inline_kb(methods, order.id, translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("order_cancel:"))
async def cb_order_cancel(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    order_id = int(callback.data.split(":", 1)[1])
    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(order_id)
    if not order or order.user_id != db_user.id:
        await callback.answer("⚠️ Buyurtma topilmadi.", show_alert=True)
        return

    if order.status not in (OrderStatus.NEW, OrderStatus.AWAITING_PAYMENT):
        await callback.answer(
            "⚠️ Tekshiruvdagi yoki bajarilayotgan buyurtmani bekor qilib bo‘lmaydi.",
            show_alert=True,
        )
        return

    await order_repo.update_status(order.id, OrderStatus.CANCELLED)
    await state.clear()
    await callback.message.edit_text(
        f"🚫 Buyurtma <code>{order.order_code}</code> bekor qilindi.",
        parse_mode="HTML",
    )
    await callback.answer()
