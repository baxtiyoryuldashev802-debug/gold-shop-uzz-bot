from __future__ import annotations

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent
from aiohttp import web

from admin import (
    owner_catalog_router,
    owner_orders_payments_router,
    owner_panel_router,
    owner_users_settings_router,
)
from config import config
from database import create_engine_and_session, init_db, seed_initial_data
from developer import developer_router
from handlers import (
    buy_gold_router,
    calculator_router,
    info_router,
    orders_router,
    start_router,
)
from middlewares import ContextMiddleware
from services import Translator
from utils import setup_logging


async def start_web() -> None:
    """Open a port so that Render treats the service as healthy."""

    async def health(request: web.Request) -> web.Response:
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "10000"))
    await web.TCPSite(runner, "0.0.0.0", port).start()


async def main() -> None:
    """Initialize database, middlewares, routers, and start polling."""
    config.ensure_directories()
    logger = setup_logging(config.logs_dir, config.log_level)

    if not config.bot_token or "Example" in config.bot_token:
        logger.error("BOT_TOKEN .env faylida ko'rsatilmagan! Iltimos, .env faylini sozlang.")
        raise SystemExit(1)

    engine, session_factory = create_engine_and_session(config.database_url)
    await init_db(engine)
    async with session_factory() as session:
        await seed_initial_data(session, config)

    translator = Translator(config.locales_dir)
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    ctx_middleware = ContextMiddleware(
        session_factory=session_factory,
        cfg=config,
        translator=translator,
    )
    dp.message.outer_middleware(ctx_middleware)
    dp.callback_query.outer_middleware(ctx_middleware)

    @dp.error()
    async def global_error_handler(event: ErrorEvent) -> None:
        logging.getLogger("gold_shop.errors").exception(
            "Unhandled error during update processing: %s", event.exception
        )

    dp.include_routers(
        start_router,
        buy_gold_router,
        calculator_router,
        orders_router,
        info_router,
        owner_panel_router,
        owner_orders_payments_router,
        owner_catalog_router,
        owner_users_settings_router,
        developer_router,
    )

    logger.info("GOLD_SHOP bot ishga tushmoqda (@gold_shop_uzz_bot)...")
    try:
        await start_web()
        await dp.start_polling(bot)
    finally:
        await engine.dispose()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
