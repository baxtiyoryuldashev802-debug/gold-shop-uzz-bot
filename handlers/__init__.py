from handlers.buy_gold import router as buy_gold_router
from handlers.calculator import router as calculator_router
from handlers.info import router as info_router
from handlers.orders import router as orders_router
from handlers.start import router as start_router

__all__ = [
    "buy_gold_router",
    "calculator_router",
    "info_router",
    "orders_router",
    "start_router",
]
