from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import User, UserRole
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.misc_repo import MiscRepository
from keyboards.admin_kb import (
    owner_package_detail_kb,
    owner_products_kb,
)
from middlewares.filters import RoleFilter
from states.bot_states import OwnerPackageState
from utils.formatters import format_gold, format_money
from utils.validators import (
    parse_non_negative_int,
    parse_positive_int,
    parse_price_int,
)

router = Router(name="owner_catalog")
router.message.filter(RoleFilter(UserRole.OWNER))
router.callback_query.filter(RoleFilter(UserRole.OWNER))


# --- Gold Packages ---
@router.callback_query(F.data == "own:products")
async def cb_products(
    callback: CallbackQuery, session: AsyncSession, cfg: Config
) -> None:
    catalog = CatalogRepository(session)
    packages = await catalog.list_packages(only_active=False)
    await callback.message.edit_text(
        "💰 <b>Mahsulotlar va narxlar:</b>",
        reply_markup=owner_products_kb(packages, cfg.currency),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "own:pkg_add")
async def cb_pkg_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(OwnerPackageState.entering_gold)
    await callback.message.answer("💎 Yangi paket uchun Gold miqdorini kiriting (masalan: 500):")
    await callback.answer()


@router.message(OwnerPackageState.entering_gold)
async def msg_pkg_gold(message: Message, state: FSMContext) -> None:
    amount = parse_positive_int(message.text or "")
    if amount is None:
        await message.answer("⚠️ Iltimos, musbat butun son kiriting.")
        return
    await state.update_data(gold_amount=amount)
    await state.set_state(OwnerPackageState.entering_price)
    await message.answer("💵 Paket narxini kiriting (so‘mda, masalan: 75000):")


@router.message(OwnerPackageState.entering_price)
async def msg_pkg_price(message: Message, state: FSMContext) -> None:
    price = parse_price_int(message.text or "")
    if price is None:
        await message.answer("⚠️ Iltimos, to‘g‘ri narx kiriting (masalan: 75000 yoki 75 000).")
        return
    await state.update_data(price=price)
    await state.set_state(OwnerPackageState.entering_discount)
    await message.answer("🎁 Chegirma foizini kiriting (0 dan 90 gacha, masalan: 0):")


@router.message(OwnerPackageState.entering_discount)
async def msg_pkg_discount(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    cfg: Config,
    db_user: User,
) -> None:
    discount = parse_non_negative_int(message.text or "")
    if discount is None or discount > 90:
        await message.answer("⚠️ 0 dan 90 gacha bo‘lgan son kiriting.")
        return

    data = await state.get_data()
    await state.clear()
    catalog = CatalogRepository(session)
    misc_repo = MiscRepository(session)
    pkg = await catalog.create_package(
        gold_amount=int(data["gold_amount"]),
        price=int(data["price"]),
        discount_percent=discount,
    )
    await misc_repo.add_log(
        db_user.telegram_id,
        "pkg_create",
        f"{pkg.gold_amount} Gold -> {pkg.price} (-{pkg.discount_percent}%)",
    )
    await message.answer(
        f"✅ Yangi paket qo‘shildi: <b>{format_gold(pkg.gold_amount)}</b> — "
        f"<b>{format_money(pkg.effective_price, cfg.currency)}</b>",
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("own:pkg_view:"))
async def cb_pkg_view(
    callback: CallbackQuery, session: AsyncSession, cfg: Config
) -> None:
    pkg_id = int(callback.data.split(":", 2)[2])
    catalog = CatalogRepository(session)
    pkg = await catalog.get_package(pkg_id)
    if not pkg:
        await callback.answer("Paket topilmadi.", show_alert=True)
        return

    text = (
        f"💎 <b>{format_gold(pkg.gold_amount)}</b>\n"
        f"💵 Asosiy narx: {format_money(pkg.price, cfg.currency)}\n"
        f"🎁 Chegirma: {pkg.discount_percent}%\n"
        f"💳 Yakuniy narx: <b>{format_money(pkg.effective_price, cfg.currency)}</b>\n"
        f"📌 Holat: {'🟢 Faol' if pkg.is_active else '🔴 Nofaol'}"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_package_detail_kb(pkg), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:pkg_price:"))
async def cb_pkg_edit_price_start(
    callback: CallbackQuery, state: FSMContext
) -> None:
    pkg_id = int(callback.data.split(":", 2)[2])
    await state.set_state(OwnerPackageState.editing_price)
    await state.update_data(edit_pkg_id=pkg_id)
    await callback.message.answer("💵 Yangi narxni kiriting:")
    await callback.answer()


@router.message(OwnerPackageState.editing_price)
async def msg_pkg_edit_price_save(
    message: Message, state: FSMContext, session: AsyncSession, cfg: Config
) -> None:
    price = parse_price_int(message.text or "")
    if price is None:
        await message.answer("⚠️ To‘g‘ri narx kiriting (masalan: 75000 yoki 75.000).")
        return
    data = await state.get_data()
    pkg_id = int(data["edit_pkg_id"])
    await state.clear()
    catalog = CatalogRepository(session)
    pkg = await catalog.update_package_price(pkg_id, price)
    if pkg:
        await message.answer(
            f"✅ Narx yangilandi: <b>{format_money(pkg.effective_price, cfg.currency)}</b>",
            parse_mode="HTML",
        )
    else:
        await message.answer("⚠️ Paket topilmadi.")


@router.callback_query(F.data.startswith("own:pkg_toggle:"))
async def cb_pkg_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    pkg_id = int(callback.data.split(":", 2)[2])
    catalog = CatalogRepository(session)
    pkg = await catalog.toggle_package(pkg_id)
    if not pkg:
        await callback.answer("Topilmadi.", show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=owner_package_detail_kb(pkg))
    await callback.answer("Holat o‘zgartirildi.")


@router.callback_query(F.data.startswith("own:pkg_del:"))
async def cb_pkg_delete(
    callback: CallbackQuery, session: AsyncSession, cfg: Config
) -> None:
    pkg_id = int(callback.data.split(":", 2)[2])
    catalog = CatalogRepository(session)
    await catalog.delete_package(pkg_id)
    packages = await catalog.list_packages(only_active=False)
    await callback.message.edit_text(
        "💰 <b>Mahsulotlar va narxlar:</b>",
        reply_markup=owner_products_kb(packages, cfg.currency),
        parse_mode="HTML",
    )
    await callback.answer("🗑 Paket o‘chirildi.")
