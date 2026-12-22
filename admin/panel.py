from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import UserRole
from database.repositories.order_repo import OrderRepository
from database.repositories.user_repo import UserRepository
from keyboards.admin_kb import owner_back_kb, owner_main_inline_kb
from middlewares.filters import MenuButtonFilter, RoleFilter
from services.i18n import Translator
from utils.formatters import format_gold, format_money

router = Router(name="owner_panel")
router.message.filter(RoleFilter(UserRole.OWNER))
router.callback_query.filter(RoleFilter(UserRole.OWNER))


@router.message(MenuButtonFilter("menu_owner_panel"))
async def open_owner_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👑 <b>Owner Admin Paneli</b>\n\nKerakli bo‘limni tanlang:",
        reply_markup=owner_main_inline_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "own:home")
async def cb_owner_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "👑 <b>Owner Admin Paneli</b>\n\nKerakli bo‘limni tanlang:",
        reply_markup=owner_main_inline_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "own:dashboard")
async def cb_owner_dashboard(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
) -> None:
    order_repo = OrderRepository(session)
    user_repo = UserRepository(session)
    stats = await order_repo.get_stats()
    total_users = await user_repo.count_all()

    text = (
        "📊 <b>Boshqaruv paneli</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{total_users}</b>\n"
        f"📦 Jami buyurtmalar: <b>{stats['total_orders']}</b>\n"
        f"⏳ Faol/kutilayotgan buyurtmalar: <b>{stats['pending_orders']}</b>\n"
        f"🧾 Tekshiruvdagi to‘lovlar: <b>{stats['pending_payments']}</b>\n"
        f"🎉 Bajarilgan buyurtmalar: <b>{stats['completed_orders']}</b>\n"
        f"💰 Umumiy tushum: <b>{format_money(stats['total_revenue'], cfg.currency)}</b>"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_back_kb(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "own:stats")
async def cb_owner_stats(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
) -> None:
    order_repo = OrderRepository(session)
    user_repo = UserRepository(session)
    stats = await order_repo.get_stats()
    total_users = await user_repo.count_all()
    banned_users = await user_repo.count_banned()

    text = (
        "📈 <b>Savdo statistikasi</b>\n\n"
        f"👥 Jami mijozlar: <b>{total_users}</b> (bloklangan: {banned_users})\n"
        f"📦 Jami buyurtmalar: <b>{stats['total_orders']}</b>\n"
        f"🎉 Bajarilgan buyurtmalar: <b>{stats['completed_orders']}</b>\n"
        f"💎 Sotilgan jami Gold: <b>{format_gold(stats['total_gold_sold'])}</b>\n"
        f"💰 Umumiy daromad: <b>{format_money(stats['total_revenue'], cfg.currency)}</b>"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_back_kb(), parse_mode="HTML"
    )
    await callback.answer()
