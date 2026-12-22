from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import OrderStatus, User, UserRole
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.misc_repo import MiscRepository
from database.repositories.order_repo import OrderRepository
from database.repositories.user_repo import UserRepository
from keyboards.customer_kb import (
    confirm_order_inline_kb,
    packages_inline_kb,
    payment_methods_inline_kb,
)
from middlewares.filters import MenuButtonFilter
from services.i18n import Translator
from services.notifications import (
    notify_owners_new_payment,
    notify_owners_skin_photo,
)
from services.pricing import calculate_marketplace_listing, calculate_order_pricing
from states.bot_states import BuyGoldState
from utils.formatters import escape_html, format_gold, format_money
from utils.validators import parse_positive_int

router = Router(name="buy_gold")


@router.message(MenuButtonFilter("menu_buy_gold"))
async def start_buy_gold(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    cfg: Config,
    lang: str,
    translator: Translator,
) -> None:
    await state.clear()
    catalog = CatalogRepository(session)
    packages = await catalog.list_packages(only_active=True)
    if not packages:
        await message.answer(translator.get(lang, "prices_empty"), parse_mode="HTML")
        return

    await state.set_state(BuyGoldState.choosing_package)
    await message.answer(
        translator.get(lang, "buy_choose_package"),
        reply_markup=packages_inline_kb(packages, cfg.currency, translator, lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "buy_cancel")
async def cb_buy_cancel(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    await state.clear()
    await callback.message.edit_text(translator.get(lang, "cancelled"))
    await callback.answer()


@router.callback_query(BuyGoldState.choosing_package, F.data.startswith("buy_pkg:"))
async def cb_choose_package(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    cfg: Config,
    lang: str,
    translator: Translator,
) -> None:
    package_id = int(callback.data.split(":", 1)[1])
    catalog = CatalogRepository(session)
    pkg = await catalog.get_package(package_id)
    if not pkg or not pkg.is_active:
        await callback.answer("⚠️ Paket topilmadi.", show_alert=True)
        return

    calc = calculate_marketplace_listing(pkg.gold_amount)
    await state.update_data(
        package_id=pkg.id,
        gold_amount=pkg.gold_amount,
        package_price=pkg.effective_price,
        standoff_id=f"Rynok ({calc.listing_price} G)",
        listing_price=calc.listing_price,
        promo_id=None,
        promo_discount_percent=0,
    )
    await _send_order_summary(callback.message, state, cfg, lang, translator, edit=True)
    await callback.answer()


@router.callback_query(BuyGoldState.choosing_package, F.data == "buy_custom_gold")
async def cb_choose_custom_gold(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    cfg: Config,
    lang: str,
    translator: Translator,
) -> None:
    misc_repo = MiscRepository(session)
    min_gold = parse_positive_int(await misc_repo.get_setting("min_gold_order", "100")) or 100
    unit_price = parse_positive_int(await misc_repo.get_setting("gold_unit_price", "115")) or 115

    await state.set_state(BuyGoldState.entering_custom_gold)
    await callback.message.edit_text(
        translator.get(
            lang,
            "buy_enter_custom_gold",
            min_gold=min_gold,
            unit_price=format_money(unit_price, cfg.currency),
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BuyGoldState.entering_custom_gold)
async def msg_enter_custom_gold(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    cfg: Config,
    lang: str,
    translator: Translator,
) -> None:
    misc_repo = MiscRepository(session)
    min_gold = parse_positive_int(await misc_repo.get_setting("min_gold_order", "100")) or 100
    unit_price = parse_positive_int(await misc_repo.get_setting("gold_unit_price", "115")) or 115

    gold_amount = parse_positive_int(message.text or "")
    if gold_amount is None or gold_amount < min_gold:
        await message.answer(
            translator.get(lang, "buy_invalid_custom_gold", min_gold=min_gold),
            parse_mode="HTML",
        )
        return

    calculated_price = gold_amount * unit_price
    calc = calculate_marketplace_listing(gold_amount)
    await state.update_data(
        package_id=None,
        gold_amount=gold_amount,
        package_price=calculated_price,
        standoff_id=f"Rynok ({calc.listing_price} G)",
        listing_price=calc.listing_price,
        promo_id=None,
        promo_discount_percent=0,
    )
    await _send_order_summary(message, state, cfg, lang, translator, edit=False)


async def _send_order_summary(
    target_msg: Message,
    state: FSMContext,
    cfg: Config,
    lang: str,
    translator: Translator,
    edit: bool = False,
) -> None:
    data = await state.get_data()
    pricing = calculate_order_pricing(
        int(data["package_price"]),
        0,
    )
    await state.update_data(
        base_price=pricing.base_price,
        discount_amount=0,
        final_price=pricing.final_price,
    )
    await state.set_state(BuyGoldState.confirming_order)

    listing_price = str(
        data.get("listing_price")
        or calculate_marketplace_listing(int(data["gold_amount"])).listing_price
    )
    text = translator.get(
        lang,
        "buy_summary",
        gold=format_gold(int(data["gold_amount"])),
        listing_price=escape_html(listing_price),
        final_price=format_money(pricing.final_price, cfg.currency),
    )
    kb = confirm_order_inline_kb(translator, lang)
    if edit:
        await target_msg.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await target_msg.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(BuyGoldState.confirming_order, F.data == "buy_confirm")
async def cb_confirm_order(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    data = await state.get_data()
    catalog = CatalogRepository(session)
    methods = await catalog.list_payment_methods(only_active=True)
    if not methods:
        await callback.answer(
            translator.get(lang, "payment_methods_empty"), show_alert=True
        )
        return

    order_repo = OrderRepository(session)
    promo_id = data.get("promo_id")
    order = await order_repo.create_order(
        user_id=db_user.id,
        package_id=data.get("package_id"),
        gold_amount=int(data["gold_amount"]),
        standoff_id=str(data["standoff_id"]),
        base_price=int(data["base_price"]),
        promo_id=promo_id,
        discount_amount=int(data["discount_amount"]),
        final_price=int(data["final_price"]),
        status=OrderStatus.NEW,
    )
    if promo_id is not None:
        await catalog.increment_promo_usage(int(promo_id))

    await state.update_data(order_id=order.id)
    await state.set_state(BuyGoldState.choosing_payment_method)
    await callback.message.edit_text(
        translator.get(lang, "order_created_choose_payment", order_code=order.order_code),
        reply_markup=payment_methods_inline_kb(methods, order.id, translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pay_method:"))
async def cb_select_payment_method(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    cfg: Config,
    lang: str,
    translator: Translator,
) -> None:
    parts = callback.data.split(":")
    order_id = int(parts[1])
    method_id = int(parts[2])

    order_repo = OrderRepository(session)
    catalog = CatalogRepository(session)
    order = await order_repo.get_by_id(order_id)
    method = await catalog.get_payment_method(method_id)
    if not order or not method:
        await callback.answer("⚠️ Buyurtma yoki to‘lov usuli topilmadi.", show_alert=True)
        return

    await order_repo.set_payment_method(order.id, method.id)
    await state.update_data(order_id=order.id, payment_method_id=method.id)
    await state.set_state(BuyGoldState.uploading_receipt)

    await callback.message.edit_text(
        translator.get(
            lang,
            "payment_details",
            method_name=escape_html(method.name),
            requisites=escape_html(method.requisites),
            amount=format_money(order.final_price, cfg.currency),
            instructions=escape_html(method.instructions),
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BuyGoldState.uploading_receipt, F.photo)
async def msg_receive_receipt_photo(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    cfg: Config,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    data = await state.get_data()
    order_id = data.get("order_id")
    if not order_id:
        await state.clear()
        return

    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(int(order_id))
    if not order:
        await state.clear()
        await message.answer("⚠️ Buyurtma topilmadi.")
        return

    file_id = message.photo[-1].file_id
    payment = await order_repo.create_payment(
        order_id=order.id,
        user_id=db_user.id,
        payment_method_id=order.payment_method_id,
        receipt_file_id=file_id,
    )
    # Never auto-approve payments: move to PAYMENT_REVIEW and notify Owners
    await order_repo.update_status(order.id, OrderStatus.PAYMENT_REVIEW)
    await state.clear()

    await message.answer(
        translator.get(lang, "payment_receipt_received", order_code=order.order_code),
        parse_mode="HTML",
    )

    user_repo = UserRepository(session)
    owners = await user_repo.list_by_role(UserRole.OWNER)
    owner_ids = list({o.telegram_id for o in owners} | cfg.owner_ids)
    await notify_owners_new_payment(
        bot=bot,
        owner_telegram_ids=owner_ids,
        order=order,
        payment=payment,
        customer=db_user,
        currency=cfg.currency,
    )


@router.message(BuyGoldState.uploading_receipt)
async def msg_expect_receipt_photo(
    message: Message,
    lang: str,
    translator: Translator,
) -> None:
    await message.answer(translator.get(lang, "payment_expect_photo"), parse_mode="HTML")


@router.callback_query(F.data.startswith("skin_upload:"))
async def cb_skin_upload_start(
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

    await state.set_state(BuyGoldState.uploading_skin_photo)
    await state.update_data(skin_order_id=order.id)
    await callback.message.answer(
        translator.get(lang, "skin_upload_prompt", order_code=order.order_code),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BuyGoldState.uploading_skin_photo, F.photo)
async def msg_receive_skin_photo(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    cfg: Config,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    data = await state.get_data()
    order_id = data.get("skin_order_id")
    if not order_id:
        await state.clear()
        return

    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(int(order_id))
    if not order:
        await state.clear()
        await message.answer("⚠️ Buyurtma topilmadi.")
        return

    skin_file_id = message.photo[-1].file_id
    await order_repo.update_status(order.id, OrderStatus.IN_PROGRESS)
    await state.clear()

    await message.answer(
        translator.get(lang, "skin_photo_sent", order_code=order.order_code),
        parse_mode="HTML",
    )

    user_repo = UserRepository(session)
    owners = await user_repo.list_by_role(UserRole.OWNER)
    owner_ids = list({o.telegram_id for o in owners} | cfg.owner_ids)
    await notify_owners_skin_photo(
        bot=bot,
        owner_telegram_ids=owner_ids,
        order=order,
        customer=db_user,
        skin_file_id=skin_file_id,
    )


@router.message(BuyGoldState.uploading_skin_photo)
async def msg_expect_skin_photo(
    message: Message,
    lang: str,
    translator: Translator,
) -> None:
    await message.answer(translator.get(lang, "skin_expect_photo"), parse_mode="HTML")
