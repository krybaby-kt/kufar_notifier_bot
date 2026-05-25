from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, TelegramObject
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.exceptions import (
    TierNotFoundError,
    UserNotFoundError,
)
from kufar_notifier_bot.application.use_cases.grant_subscription import (
    GrantSubscriptionUseCase,
)
from kufar_notifier_bot.application.use_cases.list_all_queries import (
    ListAllQueriesUseCase,
)
from kufar_notifier_bot.application.use_cases.list_subscribers import (
    ListSubscribersUseCase,
)
from kufar_notifier_bot.application.use_cases.list_tiers import ListTiersUseCase
from kufar_notifier_bot.application.use_cases.revoke_subscription import (
    RevokeSubscriptionUseCase,
)
from kufar_notifier_bot.application.use_cases.update_tier import UpdateTierUseCase
from kufar_notifier_bot.domain.exceptions import (
    DomainValidationError,
    InvalidSubscriptionDurationException,
)
from kufar_notifier_bot.domain.value_objects.subscription_duration import (
    SubscriptionDuration,
)
from kufar_notifier_bot.presentation.bot.formatters import (
    chunk_message,
    format_all_queries,
    format_dt,
    format_subscribers,
)
from kufar_notifier_bot.presentation.bot.fsm_anchor import (
    edit_or_send as _edit_or_send,
)
from kufar_notifier_bot.presentation.bot.fsm_anchor import (
    store_anchor as _store_anchor,
)
from kufar_notifier_bot.presentation.bot.keyboards import (
    MAIN_MENU_ADMIN,
    admin_menu_keyboard,
    back_to_admin_menu_keyboard,
    revoke_confirm_keyboard,
    tier_field_keyboard,
    tier_picker_keyboard,
)
from kufar_notifier_bot.presentation.bot.states import (
    EditTierStates,
    GrantSubscriptionStates,
    RevokeSubscriptionStates,
)

_ADMIN_MENU_TEXT = "🛠 <b>Админ меню</b>\nВыбери действие:"

SUBSCRIPTION_DURATION_DAYS = 30


class AdminOnlyMiddleware(BaseMiddleware):
    """Drop updates for non-admin users so admin handlers never run for them."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: UserDTO | None = data.get("user")
        if user is None or user.status.value != "admin":
            return None
        return await handler(event, data)


router = Router(name="admin")
router.message.middleware(AdminOnlyMiddleware())
router.callback_query.middleware(AdminOnlyMiddleware())


@router.message(F.text == MAIN_MENU_ADMIN)
async def open_admin_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        _ADMIN_MENU_TEXT,
        reply_markup=admin_menu_keyboard(),
    )


@router.callback_query(F.data == "admin:back")
async def cb_admin_back(callback: CallbackQuery, state: FSMContext) -> None:
    """Universal «Back to admin menu» — clears any active FSM and re-renders
    the root menu in place.
    """
    await state.clear()
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            _ADMIN_MENU_TEXT,
            reply_markup=admin_menu_keyboard(),
        )
    await callback.answer()


async def _show_text_chunks(callback: CallbackQuery, text: str) -> None:
    """Replace the admin-menu message with the first chunk; the rest (if any)
    go as follow-up messages. A «↩️ В админ меню» footer is attached to the
    last chunk so the admin always has a one-tap way back.
    """
    if not isinstance(callback.message, Message):
        return
    chunks = chunk_message(text)
    last_idx = len(chunks) - 1
    if last_idx == 0:
        await callback.message.edit_text(
            chunks[0],
            reply_markup=back_to_admin_menu_keyboard(),
        )
        return
    await callback.message.edit_text(chunks[0])
    for i, extra in enumerate(chunks[1:], start=1):
        markup = back_to_admin_menu_keyboard() if i == last_idx else None
        await callback.message.answer(extra, reply_markup=markup)


@router.callback_query(F.data == "admin:subs")
@inject
async def cb_admin_subs(
    callback: CallbackQuery,
    list_subs: FromDishka[ListSubscribersUseCase],
) -> None:
    users = await list_subs()
    await _show_text_chunks(callback, format_subscribers(users))
    await callback.answer()


@router.callback_query(F.data == "admin:queries")
@inject
async def cb_admin_all_queries(
    callback: CallbackQuery,
    list_all: FromDishka[ListAllQueriesUseCase],
) -> None:
    queries = await list_all()
    await _show_text_chunks(callback, format_all_queries(queries))
    await callback.answer()


@router.callback_query(F.data == "admin:grant")
async def cb_admin_grant_start(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.set_state(GrantSubscriptionStates.waiting_for_user_id)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "Введи Telegram <b>ID пользователя</b>, которому выдать подписку.\n"
            "Для отмены — /cancel.",
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.message(F.text == "/cancel", GrantSubscriptionStates.waiting_for_user_id)
@router.message(F.text == "/cancel", GrantSubscriptionStates.waiting_for_tier)
@router.message(F.text == "/cancel", RevokeSubscriptionStates.waiting_for_user_id)
@router.message(F.text == "/cancel", EditTierStates.waiting_for_value)
async def cmd_cancel_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.")


@router.message(GrantSubscriptionStates.waiting_for_user_id)
@inject
async def msg_admin_grant_user_id(
    message: Message,
    state: FSMContext,
    bot: Bot,
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    raw = (message.text or "").strip()
    try:
        user_id = int(raw)
    except ValueError:
        await message.answer("ID должен быть числом. /cancel чтобы отменить.")
        return
    await state.update_data(user_id=user_id)
    await state.set_state(GrantSubscriptionStates.waiting_for_tier)
    tiers = await list_tiers()
    if not tiers:
        await state.clear()
        await message.answer("❌ Тарифы не настроены в БД.")
        return
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=message,
        text=(
            f"Выбери тариф для <code>{user_id}</code> (срок: "
            f"<b>{SUBSCRIPTION_DURATION_DAYS} дн.</b>):"
        ),
        reply_markup=tier_picker_keyboard(
            [t.name for t in tiers],
            prefix="admin:grant_tier",
        ),
    )


@router.callback_query(
    F.data.startswith("admin:grant_tier:"),
    GrantSubscriptionStates.waiting_for_tier,
)
@inject
async def cb_admin_grant_confirm(
    callback: CallbackQuery,
    state: FSMContext,
    grant: FromDishka[GrantSubscriptionUseCase],
) -> None:
    tier_name = (callback.data or "").split(":", maxsplit=2)[-1]
    data = await state.get_data()
    user_id = data.get("user_id")
    if user_id is None:
        await state.clear()
        await callback.answer("Сессия истекла, начни заново", show_alert=True)
        return
    try:
        duration = SubscriptionDuration(days=SUBSCRIPTION_DURATION_DAYS)
    except InvalidSubscriptionDurationException as e:
        await callback.answer(str(e), show_alert=True)
        return

    try:
        user = await grant(
            user_id=int(user_id),
            tier_name=tier_name,
            duration=duration,
        )
    except UserNotFoundError:
        await state.clear()
        if isinstance(callback.message, Message):
            await callback.message.answer(
                f"❌ Пользователь <code>{user_id}</code> не найден. "
                "Он должен сначала запустить бота.",
            )
        await callback.answer()
        return
    except TierNotFoundError:
        await state.clear()
        if isinstance(callback.message, Message):
            await callback.message.answer(
                f"❌ Тариф {tier_name!r} не найден в БД.",
            )
        await callback.answer()
        return

    until = (
        format_dt(user.subscription_paid_until) if user.subscription_paid_until else "—"
    )
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            f"✅ <b>{tier_name}</b> выдан пользователю <code>{user_id}</code> "
            f"на {SUBSCRIPTION_DURATION_DAYS} дн., до {until}.",
            reply_markup=back_to_admin_menu_keyboard(),
        )
    await state.clear()
    await callback.answer("Выдано")


@router.callback_query(F.data == "admin:revoke")
async def cb_admin_revoke_start(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.set_state(RevokeSubscriptionStates.waiting_for_user_id)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "Введи Telegram <b>ID пользователя</b>, у которого забрать подписку.\n"
            "Очистится: подписка, срок, триал.\n"
            "/cancel чтобы отменить.",
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.message(RevokeSubscriptionStates.waiting_for_user_id)
@inject
async def msg_admin_revoke_user_id(
    message: Message,
    state: FSMContext,
    bot: Bot,
) -> None:
    raw = (message.text or "").strip()
    try:
        user_id = int(raw)
    except ValueError:
        await message.answer("ID должен быть числом. /cancel чтобы отменить.")
        return
    await state.set_state(RevokeSubscriptionStates.waiting_for_confirm)
    await state.update_data(user_id=user_id)
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=message,
        text=(
            f"Точно забрать подписку у <code>{user_id}</code>? "
            "Действие необратимо — придётся выдавать заново."
        ),
        reply_markup=revoke_confirm_keyboard(user_id),
    )


@router.callback_query(
    F.data.startswith("admin:revoke_confirm:"),
    RevokeSubscriptionStates.waiting_for_confirm,
)
@inject
async def cb_admin_revoke_confirm(
    callback: CallbackQuery,
    state: FSMContext,
    revoke: FromDishka[RevokeSubscriptionUseCase],
) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        user_id = int(raw)
    except ValueError:
        await callback.answer("Некорректный id", show_alert=True)
        return
    try:
        await revoke(user_id=user_id)
    except UserNotFoundError:
        if isinstance(callback.message, Message):
            await callback.message.edit_text(
                f"❌ Пользователь <code>{user_id}</code> не найден.",
                reply_markup=back_to_admin_menu_keyboard(),
            )
        await state.clear()
        await callback.answer()
        return

    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            f"🚫 Подписка и триал у <code>{user_id}</code> очищены.",
            reply_markup=back_to_admin_menu_keyboard(),
        )
    await state.clear()
    await callback.answer("Готово")


def _format_tier_card(name: str, ql: int, interval: int, price_byn: int) -> str:
    rub = price_byn / 100
    freq = (
        f"раз в {interval // 60} мин"
        if interval >= 60 and interval % 60 == 0
        else f"раз в {interval} сек"
    )
    return (
        f"⚙️ <b>Тариф {name}</b>\n\n"
        f"🔢 Лимит запросов: <b>{ql}</b>\n"
        f"⏱ Частота: <b>{freq}</b> ({interval} сек)\n"
        f"💵 Цена: <b>{rub:.2f} BYN</b>\n"
    )


@router.callback_query(F.data == "admin:tiers")
@inject
async def cb_admin_tiers(
    callback: CallbackQuery,
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    tiers = await list_tiers()
    if not isinstance(callback.message, Message):
        await callback.answer()
        return
    if not tiers:
        await callback.message.edit_text("Тарифы не настроены.")
        await callback.answer()
        return
    await callback.message.edit_text(
        "⚙️ <b>Условия подписок</b>\nВыбери тариф для редактирования:",
        reply_markup=tier_picker_keyboard(
            [t.name for t in tiers],
            prefix="admin:tier_open",
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:tier_open:"))
@inject
async def cb_admin_tier_open(
    callback: CallbackQuery,
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    name = (callback.data or "").split(":", maxsplit=2)[-1]
    tiers = await list_tiers()
    t = next((t for t in tiers if t.name == name), None)
    if t is None:
        await callback.answer("Тариф не найден", show_alert=True)
        return
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            _format_tier_card(
                t.name,
                t.query_limit,
                t.parse_interval_seconds,
                t.price_byn,
            ),
            reply_markup=tier_field_keyboard(t.name),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:tier_edit:"))
async def cb_admin_tier_edit_start(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    raw = (callback.data or "").split(":", maxsplit=3)
    if len(raw) < 4:
        await callback.answer("Неверный формат", show_alert=True)
        return
    _, _, tier_name, field = raw
    if field not in ("query_limit", "interval", "price"):
        await callback.answer("Неизвестное поле", show_alert=True)
        return
    await state.set_state(EditTierStates.waiting_for_value)
    await state.update_data(tier_name=tier_name, field=field)
    prompts = {
        "query_limit": "Введи новый <b>лимит запросов</b> (целое число ≥ 1):",
        "interval": (
            "Введи новый <b>интервал парсинга</b> в секундах (целое число ≥ 15).\n"
            "Примеры: 15, 30, 60, 300."
        ),
        "price": "Введи новую <b>цену в BYN</b> (целое число ≥ 0):",
    }
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            f"⚙️ Тариф <b>{tier_name}</b>. {prompts[field]}\n/cancel чтобы отменить.",
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.message(EditTierStates.waiting_for_value)
@inject
async def msg_admin_tier_edit_submit(
    message: Message,
    state: FSMContext,
    bot: Bot,
    update_tier: FromDishka[UpdateTierUseCase],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    raw = (message.text or "").strip()
    try:
        value = int(raw)
    except ValueError:
        await message.answer("Ожидаю целое число. /cancel чтобы отменить.")
        return
    data = await state.get_data()
    tier_name = data.get("tier_name")
    field = data.get("field")
    if not tier_name or not field:
        await state.clear()
        await message.answer("Сессия истекла. Начни заново.")
        return
    kwargs: dict[str, int] = {}
    if field == "query_limit":
        kwargs["query_limit"] = value
    elif field == "interval":
        kwargs["parse_interval_seconds"] = value
    elif field == "price":
        kwargs["price_byn"] = value * 100
    try:
        await update_tier(name=str(tier_name), **kwargs)
    except TierNotFoundError:
        await state.clear()
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=message,
            text=f"❌ Тариф {tier_name!r} не найден.",
            reply_markup=back_to_admin_menu_keyboard(),
        )
        return
    except DomainValidationError as e:
        await message.answer(f"❌ {e}. Попробуй ещё раз или /cancel.")
        return

    tiers = await list_tiers()
    t = next((t for t in tiers if t.name == tier_name), None)
    if t is None:
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=message,
            text="✅ Обновлено.",
        )
        await state.clear()
        return
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=message,
        text="✅ Обновлено.\n\n"
        + _format_tier_card(
            t.name,
            t.query_limit,
            t.parse_interval_seconds,
            t.price_byn,
        ),
        reply_markup=tier_field_keyboard(t.name),
    )
    await state.clear()
