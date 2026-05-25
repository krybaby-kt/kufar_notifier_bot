from aiogram import Router

from kufar_notifier_bot.presentation.bot.handlers import admin, common, queries


def setup_routers() -> Router:
    """Build the top-level router with all feature routers attached."""
    root = Router(name="root")
    root.include_router(admin.router)
    root.include_router(queries.router)
    root.include_router(common.router)
    return root
