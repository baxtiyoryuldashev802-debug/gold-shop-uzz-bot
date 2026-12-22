from admin.catalog_admin import router as owner_catalog_router
from admin.orders_payments import router as owner_orders_payments_router
from admin.panel import router as owner_panel_router
from admin.users_settings import router as owner_users_settings_router

__all__ = [
    "owner_catalog_router",
    "owner_orders_payments_router",
    "owner_panel_router",
    "owner_users_settings_router",
]
