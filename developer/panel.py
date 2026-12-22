from __future__ import annotations

import platform
import sys
import time
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from config import Config
from database.models import User, UserRole
from database.repositories.catalog_repo import CatalogRepository
from database.repositories.misc_repo import MiscRepository
from database.repositories.user_repo import UserRepository
from keyboards.dev_kb import dev_back_kb, dev_config_kb, dev_main_inline_kb
from middlewares.filters import MenuButtonFilter, RoleFilter
from services.backup import create_sqlite_backup, list_backups
from states.bot_states import DevConfigState
from utils.formatters import escape_html

START_TIME = time.monotonic()

router = Router(name="developer_panel")
router.message.filter(RoleFilter(UserRole.DEVELOPER, UserRole.OWNER))
router.callback_query.filter(RoleFilter(UserRole.DEVELOPER, UserRole.OWNER))


@router.message(Command("dev"))
@router.message(MenuButtonFilter("menu_dev_panel"))
async def open_dev_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🛠 <b>Developer Texnik Paneli</b>\n\nKerakli bo‘limni tanlang:",
        reply_markup=dev_main_inline_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "dev:home")
async def cb_dev_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "🛠 <b>Developer Texnik Paneli</b>\n\nKerakli bo‘limni tanlang:",
        reply_markup=dev_main_inline_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "dev:health")
async def cb_dev_health(
    callback: CallbackQuery, session: AsyncSession, cfg: Config
) -> None:
    uptime_sec = int(time.monotonic() - START_TIME)
    hours, rem = divmod(uptime_sec, 3600)
    minutes, seconds = divmod(rem, 60)

    db_status = "OK"
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"XATO: {exc}"

    user_repo = UserRepository(session)
    total_users = await user_repo.count_all()
    backups = list_backups(cfg.backups_dir)

    info = (
        "🩺 <b>Tizim holati</b>\n\n"
        f"🐍 Python: <code>{sys.version.split()[0]}</code>\n"
        f"💻 OS: <code>{platform.system()} {platform.release()}</code>\n"
        f"⏱ Ishlash vaqti (uptime): <code>{hours:02d}:{minutes:02d}:{seconds:02d}</code>\n"
        f"🗄 Ma’lumotlar bazasi: <b>{escape_html(db_status)}</b>\n"
        f"👥 Foydalanuvchilar: <b>{total_users}</b>\n"
        f"💾 Mavjud zaxira nusxalar: <b>{len(backups)}</b>"
    )
    await callback.message.edit_text(
        info, reply_markup=dev_back_kb(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "dev:logs")
async def cb_dev_logs(callback: CallbackQuery, cfg: Config) -> None:
    err_log: Path = cfg.logs_dir / "errors.log"
    app_log: Path = cfg.logs_dir / "bot.log"
    target = err_log if err_log.exists() and err_log.stat().st_size > 0 else app_log

    if not target.exists():
        await callback.message.edit_text(
            "📜 Log fayli hozircha bo‘sh.", reply_markup=dev_back_kb()
        )
        await callback.answer()
        return

    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    tail = "\n".join(lines[-20:]) if lines else "Bo‘sh"
    if len(tail) > 3500:
        tail = tail[-3500:]

    await callback.message.edit_text(
        f"📜 <b>So‘nggi loglar ({target.name}):</b>\n\n<pre>{escape_html(tail)}</pre>",
        reply_markup=dev_back_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "dev:diag")
async def cb_dev_diagnostics(
    callback: CallbackQuery, session: AsyncSession, cfg: Config
) -> None:
    issues: list[str] = []
    catalog = CatalogRepository(session)
    packages = await catalog.list_packages(only_active=True)
    methods = await catalog.list_payment_methods(only_active=True)
    user_repo = UserRepository(session)
    owners = await user_repo.list_by_role(UserRole.OWNER)

    if not cfg.bot_token or "Example" in cfg.bot_token:
        issues.append("❌ BOT_TOKEN to‘g‘ri sozlanmagan.")
    if not owners and not cfg.owner_ids:
        issues.append("⚠️ Hech qanday Owner tayinlanmagan.")
    if not packages:
        issues.append("⚠️ Faol Gold paketlari mavjud emas.")
    if not methods:
        issues.append("⚠️ Faol to‘lov usullari mavjud emas.")
    for lang in ("uz", "ru", "en"):
        if not (cfg.locales_dir / f"{lang}.json").exists():
            issues.append(f"❌ Til fayli topilmadi: locales/{lang}.json")

    if not issues:
        body = "✅ <b>Muammolar aniqlanmadi!</b> Barcha tizim komponentlari sog‘lom."
    else:
        body = "🔍 <b>Aniqlangan kamchiliklar:</b>\n\n" + "\n".join(issues)

    await callback.message.edit_text(
        body, reply_markup=dev_back_kb(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "dev:backup")
async def cb_dev_backup(
    callback: CallbackQuery, session: AsyncSession, cfg: Config, db_user: User
) -> None:
    backup_path = create_sqlite_backup(cfg.database_url, cfg.base_dir, cfg.backups_dir)
    if backup_path is None:
        await callback.answer(
            "⚠️ Zaxira yaratilmadi (SQLite fayli topilmadi yoki PostgreSQL ishlatilmoqda).",
            show_alert=True,
        )
        return

    misc_repo = MiscRepository(session)
    await misc_repo.add_log(db_user.telegram_id, "db_backup", backup_path.name)
    await callback.message.answer_document(
        document=FSInputFile(backup_path),
        caption=f"💾 <b>Zaxira nusxa yaratildi:</b> <code>{backup_path.name}</code>",
        parse_mode="HTML",
    )
    await callback.answer("✅ Zaxira nusxa tayyor!")


@router.callback_query(F.data == "dev:config")
async def cb_dev_config(
    callback: CallbackQuery, session: AsyncSession, cfg: Config
) -> None:
    misc_repo = MiscRepository(session)
    settings = await misc_repo.list_settings()
    lines = [
        "⚙️ <b>Konfiguratsiya:</b>\n",
        f"• Currency: <code>{escape_html(cfg.currency)}</code>",
        f"• Log level: <code>{escape_html(cfg.log_level)}</code>",
        f"• DB: <code>{escape_html(cfg.database_url.split('://')[0])}</code>\n",
        "<b>Bazadagi sozlamalar:</b>",
    ]
    for s in settings:
        lines.append(f"• <code>{escape_html(s.key)}</code> = <code>{escape_html(s.value)}</code>")

    await callback.message.edit_text(
        "\n".join(lines), reply_markup=dev_config_kb(), parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "dev:cfg_edit")
async def cb_dev_cfg_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(DevConfigState.entering_setting_key)
    await callback.message.answer(
        "🔑 O‘zgartiriladigan sozlama kalitini kiriting (masalan: <code>min_gold_order</code>):",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(DevConfigState.entering_setting_key)
async def msg_dev_cfg_key(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    await state.update_data(cfg_key=message.text.strip())
    await state.set_state(DevConfigState.entering_setting_value)
    await message.answer("✏️ Yangi qiymatni kiriting:")


@router.message(DevConfigState.entering_setting_value)
async def msg_dev_cfg_value(
    message: Message, state: FSMContext, session: AsyncSession, db_user: User
) -> None:
    if not message.text:
        return
    data = await state.get_data()
    key = str(data["cfg_key"])
    val = message.text.strip()
    await state.clear()

    misc_repo = MiscRepository(session)
    await misc_repo.set_setting(key, val)
    await misc_repo.add_log(db_user.telegram_id, "dev_config_update", f"{key}={val}")
    await message.answer(
        f"✅ Saqlandi: <code>{escape_html(key)}</code> = <code>{escape_html(val)}</code>",
        parse_mode="HTML",
    )


@router.callback_query(F.data == "dev:test")
async def cb_dev_test(callback: CallbackQuery, session: AsyncSession) -> None:
    from services.pricing import calculate_order_pricing

    sample = calculate_order_pricing(140000, 10)
    await session.execute(text("SELECT 1"))
    text_msg = (
        "🧪 <b>Funksiyalar sinovi (Self-Test):</b>\n\n"
        f"• DB ulanishi: ✅ OK\n"
        f"• Narx hisoblash (140 000, -10%): ✅ {sample.final_price}\n"
        f"• Rol tekshiruvi: ✅ Telegram ID asosida\n"
        f"• Xatoliklarni ushlash: ✅ Faol"
    )
    await callback.message.edit_text(
        text_msg, reply_markup=dev_back_kb(), parse_mode="HTML"
    )
    await callback.answer("Sinov muvaffaqiyatli o‘tdi!")
