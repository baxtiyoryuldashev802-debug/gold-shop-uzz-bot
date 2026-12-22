from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import User, UserRole
from database.repositories.misc_repo import MiscRepository
from database.repositories.user_repo import UserRepository
from keyboards.admin_kb import (
    owner_admins_kb,
    owner_customers_kb,
    owner_reviews_kb,
    owner_settings_kb,
)
from middlewares.filters import RoleFilter
from states.bot_states import OwnerAdminManageState, OwnerSettingState
from utils.formatters import escape_html
from utils.validators import parse_positive_int

router = Router(name="owner_users_settings")
router.message.filter(RoleFilter(UserRole.OWNER))
router.callback_query.filter(RoleFilter(UserRole.OWNER))


# --- Customers ---
@router.callback_query(F.data == "own:customers")
async def cb_customers(callback: CallbackQuery, session: AsyncSession) -> None:
    user_repo = UserRepository(session)
    customers = await user_repo.list_recent_customers(limit=15)
    if not customers:
        await callback.answer("Hozircha mijozlar yo‘q.", show_alert=True)
        return
    await callback.message.edit_text(
        "👥 <b>So‘nggi mijozlar:</b>\n\nBan/Unban qilish uchun tugmani bosing:",
        reply_markup=owner_customers_kb(customers),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:cust_ban:"))
async def cb_toggle_customer_ban(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    tg_id = int(callback.data.split(":", 2)[2])
    user_repo = UserRepository(session)
    target = await user_repo.get_by_telegram_id(tg_id)
    if not target or target.role != UserRole.CUSTOMER:
        await callback.answer("Mijoz topilmadi.", show_alert=True)
        return

    await user_repo.set_banned(tg_id, not target.is_banned)
    misc_repo = MiscRepository(session)
    await misc_repo.add_log(
        db_user.telegram_id,
        "customer_ban_toggle",
        f"tg_id={tg_id} banned={not target.is_banned}",
    )
    customers = await user_repo.list_recent_customers(limit=15)
    await callback.message.edit_reply_markup(reply_markup=owner_customers_kb(customers))
    await callback.answer("Mijoz holati yangilandi.")


@router.callback_query(F.data.startswith("own:cust_noop:"))
async def cb_customer_info(callback: CallbackQuery, session: AsyncSession) -> None:
    tg_id = int(callback.data.split(":", 2)[2])
    user_repo = UserRepository(session)
    u = await user_repo.get_by_telegram_id(tg_id)
    if not u:
        await callback.answer()
        return
    uname = f"@{u.username}" if u.username else "yo‘q"
    await callback.answer(
        f"{u.full_name} | {uname} | ID: {u.telegram_id} | Til: {u.language}",
        show_alert=True,
    )


# --- Reviews ---
@router.callback_query(F.data == "own:reviews")
async def cb_reviews(callback: CallbackQuery, session: AsyncSession) -> None:
    misc_repo = MiscRepository(session)
    reviews = await misc_repo.list_reviews(only_approved=False, limit=15)
    if not reviews:
        await callback.answer("Fikrlar mavjud emas.", show_alert=True)
        return
    lines = ["⭐ <b>Mijozlar fikrlari boshqaruvi:</b>\n"]
    for r in reviews[:5]:
        author = escape_html(r.user.full_name if r.user else "Mijoz")
        lines.append(f"#{r.id} ({r.rating}⭐) {author}: <i>{escape_html(r.comment[:60])}</i>")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=owner_reviews_kb(reviews),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("own:rev_toggle:"))
async def cb_review_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    rev_id = int(callback.data.split(":", 2)[2])
    misc_repo = MiscRepository(session)
    await misc_repo.toggle_review(rev_id)
    reviews = await misc_repo.list_reviews(only_approved=False, limit=15)
    await callback.message.edit_reply_markup(reply_markup=owner_reviews_kb(reviews))
    await callback.answer("Ko‘rinish holati o‘zgartirildi.")


@router.callback_query(F.data.startswith("own:rev_del:"))
async def cb_review_delete(callback: CallbackQuery, session: AsyncSession) -> None:
    rev_id = int(callback.data.split(":", 2)[2])
    misc_repo = MiscRepository(session)
    await misc_repo.delete_review(rev_id)
    reviews = await misc_repo.list_reviews(only_approved=False, limit=15)
    if not reviews:
        from keyboards.admin_kb import owner_back_kb

        await callback.message.edit_text(
            "⭐ Barcha fikrlar o‘chirildi.", reply_markup=owner_back_kb()
        )
    else:
        await callback.message.edit_reply_markup(reply_markup=owner_reviews_kb(reviews))
    await callback.answer("🗑 O‘chirildi.")


# --- Administrators ---
@router.callback_query(F.data == "own:admins")
async def cb_admins(callback: CallbackQuery, session: AsyncSession) -> None:
    user_repo = UserRepository(session)
    admins = await user_repo.list_admins()
    await callback.message.edit_text(
        "👨‍💻 <b>Administratorlar</b>\n\n"
        "Ruxsatlar faqat Telegram ID orqali tekshiriladi.",
        reply_markup=owner_admins_kb(admins),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "own:adm_add_dev")
async def cb_add_dev_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(OwnerAdminManageState.entering_telegram_id)
    await callback.message.answer(
        "👨‍💻 Developer qilib tayinlanadigan foydalanuvchining <b>Telegram ID</b> raqamini kiriting:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(OwnerAdminManageState.entering_telegram_id)
async def msg_add_dev_id(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    tg_id = parse_positive_int(message.text or "")
    if tg_id is None:
        await message.answer("⚠️ To‘g‘ri Telegram ID kiriting (raqam).")
        return

    await state.clear()
    user_repo = UserRepository(session)
    target = await user_repo.get_by_telegram_id(tg_id)
    if target is None:
        target, _ = await user_repo.get_or_create(
            telegram_id=tg_id,
            username=None,
            full_name="Developer",
            default_role=UserRole.DEVELOPER,
        )
    elif target.role == UserRole.OWNER:
        await message.answer("⚠️ Bu foydalanuvchi allaqachon Owner!")
        return
    else:
        await user_repo.set_role(tg_id, UserRole.DEVELOPER)

    misc_repo = MiscRepository(session)
    await misc_repo.add_log(db_user.telegram_id, "add_developer", f"tg_id={tg_id}")
    await message.answer(
        f"✅ Telegram ID <code>{tg_id}</code> Developer etib tayinlandi.",
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("own:adm_rem:"))
async def cb_remove_dev(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
    db_user: User,
) -> None:
    tg_id = int(callback.data.split(":", 2)[2])
    if tg_id in cfg.owner_ids:
        await callback.answer("⛔ Ownerni o‘chirish mumkin emas!", show_alert=True)
        return

    user_repo = UserRepository(session)
    target = await user_repo.get_by_telegram_id(tg_id)
    if not target or target.role == UserRole.OWNER:
        await callback.answer("⛔ Owner huquqini olib bo‘lmaydi!", show_alert=True)
        return

    await user_repo.set_role(tg_id, UserRole.CUSTOMER)
    misc_repo = MiscRepository(session)
    await misc_repo.add_log(db_user.telegram_id, "remove_developer", f"tg_id={tg_id}")
    admins = await user_repo.list_admins()
    await callback.message.edit_reply_markup(reply_markup=owner_admins_kb(admins))
    await callback.answer("Developer huquqi olib tashlandi.")


@router.callback_query(F.data.startswith("own:adm_noop:"))
async def cb_admin_noop(callback: CallbackQuery) -> None:
    await callback.answer()


# --- Bot Settings ---
@router.callback_query(F.data == "own:settings")
async def cb_settings(callback: CallbackQuery, session: AsyncSession, cfg: Config) -> None:
    misc_repo = MiscRepository(session)
    maint = await misc_repo.get_setting("maintenance_mode", "off")
    support = await misc_repo.get_setting("support_contact", "@gold_shop_admin")
    unit_price = await misc_repo.get_setting("gold_unit_price", "115")
    text = (
        "⚙️ <b>Bot sozlamalari</b>\n\n"
        f"🛠 Texnik rejim: <b>{maint}</b>\n"
        f"💎 1 Gold narxi: <b>{escape_html(unit_price)} {escape_html(cfg.currency)}</b>\n"
        f"💬 Yordam kontakti: <b>{escape_html(support)}</b>"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_settings_kb(maint), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "own:set_unit_price")
async def cb_set_unit_price_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(OwnerSettingState.entering_value)
    await state.update_data(setting_key="gold_unit_price")
    await callback.message.answer(
        "💎 1 Gold uchun yangi narxni kiriting (masalan: 115):"
    )
    await callback.answer()


@router.callback_query(F.data == "own:set_maint")
async def cb_toggle_maintenance(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    misc_repo = MiscRepository(session)
    curr = await misc_repo.get_setting("maintenance_mode", "off")
    new_val = "off" if curr == "on" else "on"
    await misc_repo.set_setting("maintenance_mode", new_val)
    await misc_repo.add_log(db_user.telegram_id, "maintenance_mode", new_val)

    support = await misc_repo.get_setting("support_contact", "@gold_shop_admin")
    text = (
        "⚙️ <b>Bot sozlamalari</b>\n\n"
        f"🛠 Texnik rejim: <b>{new_val}</b>\n"
        f"💬 Yordam kontakti: <b>{escape_html(support)}</b>"
    )
    await callback.message.edit_text(
        text, reply_markup=owner_settings_kb(new_val), parse_mode="HTML"
    )
    await callback.answer(f"Texnik rejim: {new_val}")


@router.callback_query(F.data == "own:set_support")
async def cb_set_support_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(OwnerSettingState.entering_value)
    await state.update_data(setting_key="support_contact")
    await callback.message.answer(
        "💬 Yangi yordam xizmati kontaktini kiriting (masalan: @gold_shop_support):"
    )
    await callback.answer()


@router.message(OwnerSettingState.entering_value)
async def msg_save_setting(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
) -> None:
    if not message.text:
        return
    data = await state.get_data()
    key = str(data.get("setting_key", "support_contact"))
    val = message.text.strip()
    await state.clear()

    misc_repo = MiscRepository(session)
    await misc_repo.set_setting(key, val)
    await misc_repo.add_log(db_user.telegram_id, "setting_update", f"{key}={val}")
    await message.answer(
        f"✅ Sozlama saqlandi: <code>{escape_html(key)}</code> = <b>{escape_html(val)}</b>",
        parse_mode="HTML",
    )
