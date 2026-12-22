from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import OrderStatus, PaymentStatus, User, UserRole
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.misc_repo import MiscRepository
from database.repositories.order_repo import OrderRepository
from keyboards.admin_kb import (
    owner_order_actions_kb,
    owner_orders_filter_kb,
    owner_orders_list_kb,
    owner_payments_menu_kb,
    owner_pm_detail_kb,
    owner_pm_list_kb,
    payment_review_inline_kb,
)
from middlewares.filters import RoleFilter
from services.i18n import Translator
from services.notifications import notify_order_status
from states.bot_states import (
    OwnerFulfillOrderState,
    OwnerPaymentMethodState,
    OwnerRejectPaymentState,
)
from utils.formatters import escape_html, format_dt, format_gold, format_money

router = Router(name="owner_orders_payments")
router.message.filter(RoleFilter(UserRole.OWNER))
router.callback_query.filter(RoleFilter(UserRole.OWNER))


# --- Orders Management ---
@router.callback_query(F.data == "own:orders")
async def cb_orders_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "📦 <b>Buyurtmalarni boshqarish</b>\n\nHolat bo‘yicha tanlang:",
        reply_markup=owner_orders_filter_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:ord_list:"))
async def cb_orders_list(
    callback: CallbackQuery,
    session: AsyncSession,
) -> None:
    filter_val = callback.data.split(":", 2)[2]
    status = None if filter_val == "all" else OrderStatus(filter_val)
    order_repo = OrderRepository(session)
    orders = await order_repo.list_orders(status=status, limit=20)
    if not orders:
        await callback.answer("Bu holatda buyurtmalar topilmadi.", show_alert=True)
        return

    await callback.message.edit_text(
        f"📦 <b>Buyurtmalar ro‘yxati ({len(orders)} ta):</b>",
        reply_markup=owner_orders_list_kb(orders),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:ord_view:"))
async def cb_order_view(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
) -> None:
    order_id = int(callback.data.split(":", 2)[2])
    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(order_id)
    if not order:
        await callback.answer("Buyurtma topilmadi.", show_alert=True)
        return

    customer_name = escape_html(order.user.full_name if order.user else "Noma'lum")
    customer_tg = order.user.telegram_id if order.user else "—"
    method_name = escape_html(order.payment_method.name if order.payment_method else "—")
    text = (
        f"📦 <b>Buyurtma:</b> <code>{order.order_code}</code>\n"
        f"👤 <b>Mijoz:</b> {customer_name} (<code>{customer_tg}</code>)\n"
        f"💎 <b>Gold:</b> {format_gold(order.gold_amount)}\n"
        f"🎯 <b>Standoff 2 ID:</b> <code>{escape_html(order.standoff_id)}</code>\n"
        f"💵 <b>Summa:</b> {format_money(order.final_price, cfg.currency)}\n"
        f"💳 <b>To‘lov usuli:</b> {method_name}\n"
        f"📌 <b>Joriy holat:</b> <b>{order.status.value}</b>\n"
        f"🕒 <b>Yaratilgan:</b> {format_dt(order.created_at)}\n\n"
        "Holatni o‘zgartirish uchun tanlang:"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_order_actions_kb(order), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:ord_st:"))
async def cb_order_change_status(
    callback: CallbackQuery,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
    translator: Translator,
) -> None:
    parts = callback.data.split(":")
    order_id = int(parts[2])
    new_status = OrderStatus(parts[3])

    order_repo = OrderRepository(session)
    misc_repo = MiscRepository(session)
    order = await order_repo.update_status(order_id, new_status)
    if not order:
        await callback.answer("Buyurtma topilmadi.", show_alert=True)
        return

    await misc_repo.add_log(
        db_user.telegram_id,
        "order_status_change",
        f"{order.order_code} -> {new_status.value}",
    )

    if order.user:
        await notify_order_status(bot, translator, order, order.user)

    await callback.answer(f"✅ Holat o‘zgartirildi: {new_status.value}", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=owner_order_actions_kb(order))


# --- Payments Review ---
@router.callback_query(F.data == "own:payments")
async def cb_payments_menu(
    callback: CallbackQuery,
    session: AsyncSession,
) -> None:
    order_repo = OrderRepository(session)
    pending = await order_repo.list_pending_payments(limit=15)
    text = (
        f"💳 <b>To‘lovlar bo‘limi</b>\n\n"
        f"🧾 Tekshiruv kutayotgan cheklar: <b>{len(pending)}</b>"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_payments_menu_kb(pending), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:pay_view:"))
async def cb_payment_view(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
) -> None:
    payment_id = int(callback.data.split(":", 2)[2])
    order_repo = OrderRepository(session)
    payment = await order_repo.get_payment(payment_id)
    if not payment or not payment.order:
        await callback.answer("To‘lov topilmadi.", show_alert=True)
        return

    order = payment.order
    cust_name = escape_html(payment.user.full_name if payment.user else "Mijoz")
    caption = (
        f"🧾 <b>To‘lov cheki #{payment.id}</b>\n\n"
        f"🆔 Buyurtma: <code>{order.order_code}</code>\n"
        f"👤 Mijoz: {cust_name}\n"
        f"💎 Gold: <b>{format_gold(order.gold_amount)}</b>\n"
        f"🎯 Standoff 2 ID: <code>{escape_html(order.standoff_id)}</code>\n"
        f"💵 Summa: <b>{format_money(order.final_price, cfg.currency)}</b>\n"
        f"📌 Chek holati: <b>{payment.status.value}</b>"
    )
    await callback.message.answer_photo(
        photo=payment.receipt_file_id,
        caption=caption,
        reply_markup=payment_review_inline_kb(payment.id)
        if payment.status == PaymentStatus.PENDING
        else None,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:pay_ok:"))
async def cb_approve_payment(
    callback: CallbackQuery,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
    translator: Translator,
) -> None:
    payment_id = int(callback.data.split(":", 2)[2])
    order_repo = OrderRepository(session)
    misc_repo = MiscRepository(session)
    payment = await order_repo.get_payment(payment_id)
    if not payment or payment.status != PaymentStatus.PENDING:
        await callback.answer("Bu to‘lov allaqachon ko‘rib chiqilgan.", show_alert=True)
        return

    await order_repo.review_payment(
        payment.id, PaymentStatus.APPROVED, db_user.telegram_id
    )
    order = await order_repo.update_status(
        payment.order_id, OrderStatus.PAYMENT_APPROVED
    )
    await misc_repo.add_log(
        db_user.telegram_id,
        "payment_approved",
        f"Payment #{payment.id} / Order {order.order_code if order else payment.order_id}",
    )

    if order and order.user:
        await notify_order_status(bot, translator, order, order.user)

    if callback.message.caption:
        await callback.message.edit_caption(
            caption=callback.message.caption + "\n\n✅ <b>TASDIQLANDI</b>",
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text("✅ To‘lov tasdiqlandi.")
    await callback.answer("✅ To‘lov tasdiqlandi!")


@router.callback_query(F.data.startswith("own:pay_no:"))
async def cb_reject_payment_start(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    payment_id = int(callback.data.split(":", 2)[2])
    order_repo = OrderRepository(session)
    payment = await order_repo.get_payment(payment_id)
    if not payment or payment.status != PaymentStatus.PENDING:
        await callback.answer("Bu to‘lov allaqachon ko‘rib chiqilgan.", show_alert=True)
        return

    await state.set_state(OwnerRejectPaymentState.entering_reason)
    await state.update_data(reject_payment_id=payment_id)
    await callback.message.answer(
        "❌ To‘lovni rad etish sababini yozing (mijozga yuboriladi):"
    )
    await callback.answer()


@router.message(OwnerRejectPaymentState.entering_reason)
async def msg_reject_payment_reason(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
    translator: Translator,
) -> None:
    reason = (message.text or "Chek tasdiqlanmadi").strip()
    data = await state.get_data()
    payment_id = int(data["reject_payment_id"])
    await state.clear()

    order_repo = OrderRepository(session)
    misc_repo = MiscRepository(session)
    payment = await order_repo.review_payment(
        payment_id, PaymentStatus.REJECTED, db_user.telegram_id, reject_reason=reason
    )
    if not payment:
        await message.answer("⚠️ To‘lov topilmadi.")
        return

    order = await order_repo.update_status(
        payment.order_id, OrderStatus.REJECTED, admin_note=reason
    )
    await misc_repo.add_log(
        db_user.telegram_id,
        "payment_rejected",
        f"Payment #{payment.id}: {reason}",
    )
    if order and order.user:
        await notify_order_status(bot, translator, order, order.user, extra_note=reason)

    await message.answer("❌ To‘lov rad etildi va mijozga xabar yuborildi.")


# --- Order Fulfillment Proof (Owner uploads bought screenshot to customer) ---
@router.callback_query(F.data.startswith("own:fulfill:"))
async def cb_fulfill_order_start(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    order_id = int(callback.data.split(":", 2)[2])
    order_repo = OrderRepository(session)
    order = await order_repo.get_by_id(order_id)
    if not order:
        await callback.answer("Buyurtma topilmadi.", show_alert=True)
        return

    await state.set_state(OwnerFulfillOrderState.uploading_proof_photo)
    await state.update_data(fulfill_order_id=order.id)
    await callback.message.answer(
        f"📸 Buyurtma <code>{order.order_code}</code> uchun Gold (skin) sotib olinganligi haqidagi rasmni shu yerga yuboring:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(OwnerFulfillOrderState.uploading_proof_photo, F.photo)
async def msg_fulfill_proof_photo(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    db_user: User,
    translator: Translator,
) -> None:
    data = await state.get_data()
    order_id = int(data["fulfill_order_id"])
    await state.clear()

    order_repo = OrderRepository(session)
    misc_repo = MiscRepository(session)
    order = await order_repo.update_status(order_id, OrderStatus.COMPLETED)
    if not order:
        await message.answer("⚠️ Buyurtma topilmadi.")
        return

    proof_file_id = message.photo[-1].file_id
    await misc_repo.add_log(
        db_user.telegram_id,
        "order_fulfilled_with_proof",
        f"Order {order.order_code}",
    )

    if order.user:
        caption = translator.get(
            order.user.language,
            "order_fulfilled_customer",
            order_code=order.order_code,
            gold=format_gold(order.gold_amount),
        )
        await bot.send_photo(
            chat_id=order.user.telegram_id,
            photo=proof_file_id,
            caption=caption,
            parse_mode="HTML",
        )

    await message.answer(
        f"🎉 Tasdiqlovchi rasm mijozga yuborildi va buyurtma <code>{order.order_code}</code> bajarildi!",
        parse_mode="HTML",
    )


@router.message(OwnerFulfillOrderState.uploading_proof_photo)
async def msg_fulfill_expect_photo(message: Message) -> None:
    await message.answer("⚠️ Iltimos, tasdiqlovchi skrinshotni <b>rasm (foto)</b> shaklida yuboring.", parse_mode="HTML")


# --- Payment Methods CRUD ---
@router.callback_query(F.data == "own:pm_list")
async def cb_pm_list(callback: CallbackQuery, session: AsyncSession) -> None:
    catalog = CatalogRepository(session)
    methods = await catalog.list_payment_methods(only_active=False)
    await callback.message.edit_text(
        "💳 <b>To‘lov usullari:</b>",
        reply_markup=owner_pm_list_kb(methods),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "own:pm_add")
async def cb_pm_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(OwnerPaymentMethodState.entering_name)
    await callback.message.answer("💳 Yangi to‘lov usuli nomini kiriting (masalan: Humo):")
    await callback.answer()


@router.message(OwnerPaymentMethodState.entering_name)
async def msg_pm_name(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    await state.update_data(pm_name=message.text.strip())
    await state.set_state(OwnerPaymentMethodState.entering_requisites)
    await message.answer("📌 To‘lov rekvizitlarini kiriting (karta raqami / hamyon):")


@router.message(OwnerPaymentMethodState.entering_requisites)
async def msg_pm_requisites(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    await state.update_data(pm_requisites=message.text.strip())
    await state.set_state(OwnerPaymentMethodState.entering_instructions)
    await message.answer("📝 Mijoz uchun qisqa yo‘riqnoma kiriting:")


@router.message(OwnerPaymentMethodState.entering_instructions)
async def msg_pm_instructions(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    data = await state.get_data()
    await state.clear()
    catalog = CatalogRepository(session)
    misc_repo = MiscRepository(session)
    method = await catalog.create_payment_method(
        name=data["pm_name"],
        requisites=data["pm_requisites"],
        instructions=(message.text or "").strip(),
    )
    await misc_repo.add_log(db_user.telegram_id, "pm_create", method.name)
    await message.answer(f"✅ To‘lov usuli qo‘shildi: <b>{escape_html(method.name)}</b>", parse_mode="HTML")


@router.callback_query(F.data.startswith("own:pm_view:"))
async def cb_pm_view(callback: CallbackQuery, session: AsyncSession) -> None:
    method_id = int(callback.data.split(":", 2)[2])
    catalog = CatalogRepository(session)
    m = await catalog.get_payment_method(method_id)
    if not m:
        await callback.answer("Topilmadi.", show_alert=True)
        return
    text = (
        f"💳 <b>{escape_html(m.name)}</b>\n"
        f"📌 Rekvizit: <code>{escape_html(m.requisites)}</code>\n"
        f"📝 Yo‘riqnoma: <i>{escape_html(m.instructions)}</i>\n"
        f"Holat: {'🟢 Faol' if m.is_active else '🔴 Nofaol'}"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_pm_detail_kb(m), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:pm_edit:"))
async def cb_pm_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    method_id = int(callback.data.split(":", 2)[2])
    await state.set_state(OwnerPaymentMethodState.editing_requisites)
    await state.update_data(edit_pm_id=method_id)
    await callback.message.answer("📌 Yangi rekvizitni kiriting:")
    await callback.answer()


@router.message(OwnerPaymentMethodState.editing_requisites)
async def msg_pm_edit_save(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text:
        return
    data = await state.get_data()
    method_id = int(data["edit_pm_id"])
    await state.clear()
    catalog = CatalogRepository(session)
    m = await catalog.update_payment_requisites(method_id, message.text.strip())
    if m:
        await message.answer("✅ Rekvizit yangilandi.")
    else:
        await message.answer("⚠️ To‘lov usuli topilmadi.")


@router.callback_query(F.data.startswith("own:pm_toggle:"))
async def cb_pm_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    method_id = int(callback.data.split(":", 2)[2])
    catalog = CatalogRepository(session)
    m = await catalog.toggle_payment_method(method_id)
    if not m:
        await callback.answer("Topilmadi.", show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=owner_pm_detail_kb(m))
    await callback.answer("Holat o‘zgartirildi.")


@router.callback_query(F.data.startswith("own:pm_del:"))
async def cb_pm_del(callback: CallbackQuery, session: AsyncSession) -> None:
    method_id = int(callback.data.split(":", 2)[2])
    catalog = CatalogRepository(session)
    await catalog.delete_payment_method(method_id)
    methods = await catalog.list_payment_methods(only_active=False)
    await callback.message.edit_text(
        "💳 <b>To‘lov usullari:</b>",
        reply_markup=owner_pm_list_kb(methods),
        parse_mode="HTML",
    )
    await callback.answer("🗑 O‘chirildi.")
