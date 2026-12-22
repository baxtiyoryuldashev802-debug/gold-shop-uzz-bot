from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import User
from database.repositories.user_repo import UserRepository
from keyboards.customer_kb import language_inline_kb, main_menu_kb
from middlewares.filters import MenuButtonFilter
from services.i18n import SUPPORTED_LANGUAGES, Translator
from utils.formatters import escape_html

router = Router(name="start")


@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_start(
    message: Message,
    state: FSMContext,
    cfg: Config,
    db_user: User,
    lang: str,
    translator: Translator,
) -> None:
    await state.clear()
    text = translator.get(
        lang,
        "welcome",
        name=escape_html(db_user.full_name),
    )
    await message.answer(
        text,
        reply_markup=main_menu_kb(
            translator,
            lang,
            db_user.role,
            show_dev=db_user.telegram_id in cfg.developer_ids,
        ),
        parse_mode="HTML",
    )


@router.message(MenuButtonFilter("menu_language"))
async def cmd_language_menu(
    message: Message,
    lang: str,
    translator: Translator,
) -> None:
    await message.answer(
        translator.get(lang, "choose_language"),
        reply_markup=language_inline_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("lang:"))
async def cb_change_language(
    callback: CallbackQuery,
    session: AsyncSession,
    cfg: Config,
    db_user: User,
    translator: Translator,
) -> None:
    new_lang = callback.data.split(":", 1)[1]
    if new_lang not in SUPPORTED_LANGUAGES:
        await callback.answer("Unsupported language", show_alert=True)
        return

    repo = UserRepository(session)
    await repo.set_language(db_user.telegram_id, new_lang)
    db_user.language = new_lang

    await callback.message.edit_text(
        translator.get(new_lang, "language_updated"),
        parse_mode="HTML",
    )
    await callback.message.answer(
        translator.get(new_lang, "welcome", name=escape_html(db_user.full_name)),
        reply_markup=main_menu_kb(
            translator,
            new_lang,
            db_user.role,
            show_dev=db_user.telegram_id in cfg.developer_ids,
        ),
        parse_mode="HTML",
    )
    await callback.answer()
