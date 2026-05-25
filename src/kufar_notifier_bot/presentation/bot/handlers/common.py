from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.use_cases.list_tiers import ListTiersUseCase
from kufar_notifier_bot.application.use_cases.list_user_queries import (
    ListUserQueriesUseCase,
)
from kufar_notifier_bot.config.settings import Settings
from kufar_notifier_bot.presentation.bot.formatters import (
    format_profile,
    format_tiers_table,
)
from kufar_notifier_bot.presentation.bot.keyboards import (
    MAIN_MENU_PROFILE,
    MAIN_MENU_SUBSCRIPTION,
    main_menu,
    subscription_keyboard,
)

router = Router(name="common")


def _effective_tier(user: UserDTO, tiers: list):
    """Return the user's currently-active tier DTO, or ``None``.

    Paid subscription wins over trial. Trial gives access to the «VIP»
    tier by convention (matching ``UserEntity.effective_tier_name``).
    """
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    paid_active = (
        user.subscription_tier
        and user.subscription_paid_until
        and user.subscription_paid_until >= now
    )
    trial_active = user.trial_until is not None and user.trial_until >= now
    tier_name = (
        user.subscription_tier if paid_active else ("VIP" if trial_active else None)
    )
    if tier_name is None:
        return None
    return next((t for t in tiers if t.name == tier_name), None)


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    user: UserDTO,
) -> None:
    await state.clear()
    greeting = f"@{user.username}" if user.username else "друг"
    await message.answer(
        f"👋 Привет, <b>{greeting}</b>!\n\n"
        "Я слежу за новыми объявлениями на Kufar по твоим запросам "
        "и присылаю уведомления, как только появится что-то новое.\n\n"
        "🎁 У тебя есть <b>1 день триала на тарифе VIP</b>. "
        "После — можно оформить подписку (см. меню «💎 Подписка»).\n\n"
        "Выбери действие в меню ниже 👇",
        reply_markup=main_menu(is_admin=user.status.value == "admin"),
    )


@router.message(F.text == MAIN_MENU_PROFILE)
@inject
async def open_profile(
    message: Message,
    state: FSMContext,
    user: UserDTO,
    list_queries: FromDishka[ListUserQueriesUseCase],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    await state.clear()
    queries = await list_queries(user_id=user.id)
    tiers = await list_tiers()
    tier = _effective_tier(user, tiers)
    await message.answer(
        format_profile(
            user,
            len(queries),
            limit=tier.query_limit if tier else 0,
            parse_interval_seconds=tier.parse_interval_seconds if tier else None,
        ),
    )


@router.message(F.text == MAIN_MENU_SUBSCRIPTION)
@inject
async def open_subscription(
    message: Message,
    state: FSMContext,
    settings: FromDishka[Settings],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    await state.clear()
    tiers = await list_tiers()
    await message.answer(
        format_tiers_table(tiers, settings.bot.support_contact),
        reply_markup=subscription_keyboard(settings.bot.support_contact),
    )
