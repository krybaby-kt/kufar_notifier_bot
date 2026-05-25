from collections.abc import Awaitable, Callable
from typing import Any, final

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.use_cases.get_or_create_user import (
    GetOrCreateUserUseCase,
)


@final
class UpsertUserMiddleware(BaseMiddleware):
    """Make sure the incoming Telegram user is persisted on every update.

    The middleware reads the request-scoped dishka container the aiogram
    integration injects under ``CONTAINER_NAME``, then puts the resulting
    ``UserDTO`` into ``data["user"]`` so handlers can use it directly.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user")
        if tg_user is None or tg_user.is_bot:
            return await handler(event, data)

        container: AsyncContainer | None = data.get(CONTAINER_NAME)
        if container is None:
            return await handler(event, data)

        use_case = await container.get(GetOrCreateUserUseCase)
        user_dto: UserDTO = await use_case(
            user_id=tg_user.id,
            username=tg_user.username,
        )
        data["user"] = user_dto
        return await handler(event, data)


def get_event_user(event: Message | CallbackQuery) -> UserDTO | None:
    """Helper used by handlers — returns the user attached by the middleware."""
    return getattr(event, "_user", None)
