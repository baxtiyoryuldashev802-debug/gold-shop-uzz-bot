from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import User
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.misc_repo import MiscRepository
from keyboards.customer_kb import (
    REVIEW_PRESETS,
    rating_inline_kb,
    review_presets_inline_kb,
    reviews_inline_kb,
)
from middlewares.filters import MenuButtonFilter
from services.i18n import Translator
from states.bot_states import ReviewState
from utils.formatters import escape_html, format_gold, format_money, star_rating

router = Router(name="info")


@router.message(MenuButtonFilter("menu_prices"))
async def show_prices(
    message: Message,
    session: AsyncSession,
    cfg: Config,
    lang: str,
    translator: Translator,
) -> None:
    catalog = CatalogRepository(session)
    packages = await catalog.list_packages(only_active=True)
    if not packages:
        await message.answer(translator.get(lang, "prices_empty"), parse_mode="HTML")
        return

    lines = [translator.get(lang, "prices_header")]
    for pkg in packages:
        if pkg.discount_percent > 0:
            lines.append(
                f"💎 <b>{format_gold(pkg.gold_amount)}</b> — "
                f"<s>{format_money(pkg.price, cfg.currency)}</s> "
                f"<b>{format_money(pkg.effective_price, cfg.currency)}</b> "
                f"<i>(-{pkg.discount_percent}%)</i>"
            )
        else:
            lines.append(
                f"💎 <b>{format_gold(pkg.gold_amount)}</b> — "
                f"<b>{format_money(pkg.effective_price, cfg.currency)}</b>"
            )

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(MenuButtonFilter("menu_payment_methods"))
async def show_payment_methods(
    message: Message,
    session: AsyncSession,
    lang: str,
    translator: Translator,
) -> None:
    catalog = CatalogRepository(session)
    methods = await catalog.list_payment_methods(only_active=True)
    if not methods:
        await message.answer(
            translator.get(lang, "payment_methods_empty"), parse_mode="HTML"
        )
        return

    lines = [translator.get(lang, "payment_methods_header")]
    for m in methods:
        lines.append(
            f"• <b>{escape_html(m.name)}</b>\n"
            f"  📌 <code>{escape_html(m.requisites)}</code>\n"
            f"  📝 <i>{escape_html(m.instructions)}</i>\n"
        )
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(MenuButtonFilter("menu_reviews"))
async def show_reviews(
    message: Message,
    session: AsyncSession,
    lang: str,
    translator: Translator,
) -> None:
    misc = MiscRepository(session)
    reviews = await misc.list_reviews(only_approved=True, limit=8)
    if not reviews:
        text = translator.get(lang, "reviews_header") + translator.get(lang, "reviews_empty")
    else:
        lines = [translator.get(lang, "reviews_header")]
        for rev in reviews:
            author = escape_html(rev.user.full_name if rev.user else "Mijoz")
            lines.append(
                f"{star_rating(rev.rating)} — <b>{author}</b>\n"
                f"<i>{escape_html(rev.comment)}</i>\n"
            )
        text = "\n".join(lines)

    await message.answer(
        text,
        reply_markup=reviews_inline_kb(translator, lang),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "leave_review")
async def cb_leave_review(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    await state.set_state(ReviewState.choosing_rating)
    await callback.message.answer(
        translator.get(lang, "review_choose_rating"),
        reply_markup=rating_inline_kb(translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(ReviewState.choosing_rating, F.data.startswith("rate:"))
async def cb_choose_rating(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    rating = int(callback.data.split(":", 1)[1])
    await state.update_data(rating=rating)
    await state.set_state(ReviewState.entering_text)
    await callback.message.edit_text(
        translator.get(lang, "review_enter_text"),
        reply_markup=review_presets_inline_kb(translator, lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(ReviewState.entering_text, F.data.startswith("rev_preset:"))
async def cb_review_preset(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    idx = int(callback.data.split(":", 1)[1])
    if idx < 0 or idx >= len(REVIEW_PRESETS):
        await callback.answer("⚠️ Noto‘g‘ri tanlov.", show_alert=True)
        return

    data = await state.get_data()
    rating = int(data.get("rating", 5))
    misc = MiscRepository(session)
    await misc.create_review(
        user_id=db_user.id,
        rating=rating,
        comment=REVIEW_PRESETS[idx],
        is_approved=True,
    )
    await state.clear()
    await callback.message.edit_text(
        translator.get(lang, "review_saved"),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(ReviewState.entering_text, F.data == "rev_custom")
async def cb_review_custom(
    callback: CallbackQuery,
    lang: str,
    translator: Translator,
) -> None:
    await callback.message.edit_text(
        translator.get(lang, "review_write_custom_prompt"),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "review_cancel")
async def cb_review_cancel(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    translator: Translator,
) -> None:
    await state.clear()
    await callback.message.edit_text(translator.get(lang, "cancelled"))
    await callback.answer()


@router.message(ReviewState.entering_text)
async def msg_save_review(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    if not message.text or len(message.text.strip()) < 3:
        await message.answer("⚠️ Kamida 3 ta belgi kiriting.")
        return

    data = await state.get_data()
    rating = int(data.get("rating", 5))
    misc = MiscRepository(session)
    await misc.create_review(
        user_id=db_user.id,
        rating=rating,
        comment=message.text.strip(),
        is_approved=True,
    )
    await state.clear()
    await message.answer(translator.get(lang, "review_saved"), parse_mode="HTML")


@router.message(MenuButtonFilter("menu_support"))
async def show_support(
    message: Message,
    session: AsyncSession,
    lang: str,
    translator: Translator,
) -> None:
    misc = MiscRepository(session)
    contact = await misc.get_setting("support_contact", "@gold_shop_admin")
    await message.answer(
        translator.get(lang, "support_info", contact=escape_html(contact)),
        parse_mode="HTML",
    )
