from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from kufar_notifier_bot.presentation.bot.handlers import setup_routers
from kufar_notifier_bot.presentation.bot.middlewares import UpsertUserMiddleware


def create_bot(token: str) -> Bot:
    return Bot(
        token=token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    upsert = UpsertUserMiddleware()
    dp.message.middleware(upsert)
    dp.callback_query.middleware(upsert)
    dp.include_router(setup_routers())
    return dp
