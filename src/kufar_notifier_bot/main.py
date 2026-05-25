import asyncio

from aiogram import Bot
from dishka import make_async_container
from dishka.integrations.aiogram import AiogramProvider, setup_dishka
import structlog

from kufar_notifier_bot.config.ioc.di import get_providers
from kufar_notifier_bot.config.logging import setup_logging
from kufar_notifier_bot.config.settings import Settings
from kufar_notifier_bot.presentation.bot.dispatcher import create_bot, create_dispatcher
from kufar_notifier_bot.presentation.bot.parser_orchestrator import (
    ParserOrchestrator,
)


async def run() -> None:
    settings = Settings()
    setup_logging(settings.log_level)
    logger = structlog.get_logger(__name__)

    if not settings.bot.bot_token:
        raise RuntimeError(
            "BOT_TOKEN is not configured. Set it in .env before starting the bot.",
        )

    bot = create_bot(settings.bot.bot_token)
    dp = create_dispatcher()

    container = make_async_container(
        *get_providers(),
        AiogramProvider(),
        context={Bot: bot},
    )
    setup_dishka(container=container, router=dp, auto_inject=False)

    orchestrator = ParserOrchestrator(container=container)
    orchestrator_task = asyncio.create_task(
        orchestrator.run(),
        name="parser-orchestrator",
    )
    logger.info("Starting Kufar notifier bot...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        orchestrator.stop()
        try:
            await asyncio.wait_for(orchestrator_task, timeout=5.0)
        except (TimeoutError, asyncio.CancelledError):
            orchestrator_task.cancel()
        await bot.session.close()
        await container.close()


def app() -> None:
    """Entry point for the ``kufar_notifier_bot`` console script."""
    asyncio.run(run())


if __name__ == "__main__":
    app()
