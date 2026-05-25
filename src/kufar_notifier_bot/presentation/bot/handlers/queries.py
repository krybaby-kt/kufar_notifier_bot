from datetime import UTC, datetime
import re
from uuid import UUID

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.exceptions import (
    NoActiveSubscriptionError,
    QueryCreationRateLimitedError,
    QueryLimitReachedError,
    QueryNotFoundError,
    UserBlockedError,
)
from kufar_notifier_bot.application.use_cases.create_query import CreateQueryUseCase
from kufar_notifier_bot.application.use_cases.delete_query import DeleteQueryUseCase
from kufar_notifier_bot.application.use_cases.get_user_query import GetUserQueryUseCase
from kufar_notifier_bot.application.use_cases.list_categories_for_query import (
    ListCategoriesForQueryUseCase,
)
from kufar_notifier_bot.application.use_cases.list_geo_nodes import (
    ListGeoNodesUseCase,
)
from kufar_notifier_bot.application.use_cases.list_tiers import ListTiersUseCase
from kufar_notifier_bot.application.use_cases.list_user_queries import (
    ListUserQueriesUseCase,
)
from kufar_notifier_bot.application.use_cases.update_query import (
    SetQueryActiveUseCase,
    SetQueryCategoryUseCase,
    SetQueryGeoUseCase,
    SetQueryPriceUseCase,
    SetQueryTitleOnlyUseCase,
    UpdateQueryTextUseCase,
)
from kufar_notifier_bot.config.settings import Settings
from kufar_notifier_bot.domain.exceptions import DomainValidationError
from kufar_notifier_bot.presentation.bot.formatters import (
    format_queries,
    format_query_detail,
)
from kufar_notifier_bot.presentation.bot.fsm_anchor import (
    edit_anchor as _edit_anchor,
)
from kufar_notifier_bot.presentation.bot.fsm_anchor import (
    edit_or_send as _edit_or_send,
)
from kufar_notifier_bot.presentation.bot.fsm_anchor import (
    store_anchor as _store_anchor,
)
from kufar_notifier_bot.presentation.bot.keyboards import (
    MAIN_MENU_QUERIES,
    category_picker_keyboard,
    confirm_delete_keyboard,
    geo_picker_keyboard,
    queries_list_keyboard,
    query_detail_keyboard,
    skip_price_keyboard,
    title_only_picker_keyboard,
)
from kufar_notifier_bot.presentation.bot.states import (
    CreateQueryStates,
    EditQueryStates,
)

router = Router(name="queries")


def _effective_tier_name(user: UserDTO, now: datetime | None = None) -> str | None:
    now = now or datetime.now(UTC)
    if (
        user.subscription_tier
        and user.subscription_paid_until is not None
        and user.subscription_paid_until >= now
    ):
        return user.subscription_tier
    if user.trial_until is not None and user.trial_until >= now:
        return "VIP"
    return None


async def _user_query_limit(
    user: UserDTO,
    list_tiers: ListTiersUseCase,
) -> int:
    tier_name = _effective_tier_name(user)
    if tier_name is None:
        return 0
    tiers = await list_tiers()
    matched = next((t for t in tiers if t.name == tier_name), None)
    return matched.query_limit if matched else 0


_GEO_COUNTRY_ID = 1


def _build_geo_options(nodes: list) -> list[tuple[str, str]]:
    """Compute ``(region_filter, label)`` pairs for the flat picker.

    ``region_filter`` is the literal value to forward to the Kufar search
    API as ``rgn``. For Минская область it becomes ``"v.or:5,7"`` because
    Минск город lives at ``region=7`` and we want both included.
    """
    oblasts = [n for n in nodes if n.parent_id == _GEO_COUNTRY_ID and n.type == "area"]
    oblasts.sort(key=lambda n: n.label)

    options: list[tuple[str, str]] = []
    for oblast in oblasts:
        if oblast.region_code is None:
            continue
        primary = oblast.region_code
        extras: list[int] = []
        for child in nodes:
            if (
                child.parent_id == oblast.id
                and child.type == "city"
                and child.region_code is not None
                and child.region_code != primary
            ):
                if child.region_code not in extras:
                    extras.append(child.region_code)
        if extras:
            rgn_value = "v.or:" + ",".join(str(r) for r in [primary, *extras])
        else:
            rgn_value = str(primary)
        options.append((rgn_value, oblast.label))
    return options


def _option_index_to_callback_id(idx: int) -> str:
    return str(idx)


PRICE_RE = re.compile(r"^\s*(\d+)?\s*-\s*(\d+)?\s*$")


def _parse_price(text: str) -> tuple[int | None, int | None]:
    text = text.strip()
    if not text:
        return None, None
    if text.isdigit():
        return int(text), None
    m = PRICE_RE.match(text)
    if not m:
        raise ValueError("bad price format")
    lo = int(m.group(1)) if m.group(1) else None
    hi = int(m.group(2)) if m.group(2) else None
    if lo is not None and hi is not None and lo > hi:
        raise ValueError("min > max")
    return lo, hi


def _label_for_cat_from_kb(
    callback: CallbackQuery,
    cat_id: int,
    prefix: str,
) -> str | None:
    msg = callback.message
    if not isinstance(msg, Message) or not msg.reply_markup:
        return None
    needle = f"{prefix}:{cat_id}"
    for row in msg.reply_markup.inline_keyboard:
        for btn in row:
            if btn.callback_data == needle:
                return re.sub(r"\s+\(\d+\)\s*$", "", btn.text or "") or None
    return None


def _queries_list_text(
    queries: list,
    limit: int,
    *,
    success_prefix: str = "",
) -> str:
    body = format_queries(queries, limit)
    return f"{success_prefix}{body}" if success_prefix else body


@router.message(F.text == MAIN_MENU_QUERIES)
@inject
async def open_queries(
    message: Message,
    state: FSMContext,
    user: UserDTO,
    list_queries: FromDishka[ListUserQueriesUseCase],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    await state.clear()
    queries = await list_queries(user_id=user.id)
    limit = await _user_query_limit(user, list_tiers)
    await message.answer(
        _queries_list_text(queries, limit),
        reply_markup=queries_list_keyboard(queries),
    )


@router.callback_query(F.data == "query:list")
@inject
async def back_to_list(
    callback: CallbackQuery,
    user: UserDTO,
    list_queries: FromDishka[ListUserQueriesUseCase],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    queries = await list_queries(user_id=user.id)
    limit = await _user_query_limit(user, list_tiers)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            _queries_list_text(queries, limit),
            reply_markup=queries_list_keyboard(queries),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("query:open:"))
@inject
async def open_query_detail(
    callback: CallbackQuery,
    user: UserDTO,
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    try:
        q = await get_query(user_id=user.id, query_id=qid)
    except QueryNotFoundError:
        await callback.answer("Запрос не найден", show_alert=True)
        return
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            format_query_detail(q),
            reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
        )
    await callback.answer()


@router.callback_query(F.data == "noop")
async def noop_cb(callback: CallbackQuery) -> None:
    await callback.answer()


@router.message(F.text == "/cancel", CreateQueryStates.waiting_for_query)
@router.message(F.text == "/cancel", CreateQueryStates.waiting_for_category)
@router.message(F.text == "/cancel", CreateQueryStates.waiting_for_price)
@router.message(F.text == "/cancel", CreateQueryStates.waiting_for_geo)
@router.message(F.text == "/cancel", CreateQueryStates.waiting_for_title_only)
@router.message(F.text == "/cancel", EditQueryStates.waiting_for_text)
@router.message(F.text == "/cancel", EditQueryStates.waiting_for_category)
@router.message(F.text == "/cancel", EditQueryStates.waiting_for_price)
@router.message(F.text == "/cancel", EditQueryStates.waiting_for_geo)
@router.message(F.text == "/cancel", EditQueryStates.waiting_for_title_only)
@inject
async def cancel_any_query_fsm(
    message: Message,
    state: FSMContext,
    bot: Bot,
) -> None:
    await _edit_anchor(state, bot, text="❌ Действие отменено.")
    await state.clear()


@router.callback_query(F.data == "query:new")
async def start_new_query(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CreateQueryStates.waiting_for_query)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "✍️ <b>Шаг 1/5</b>. Отправь поисковый запрос для Kufar.\n"
            "Например: <code>iphone 13</code>.\n\n"
            "Для отмены — /cancel.",
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.message(CreateQueryStates.waiting_for_query)
@inject
async def submit_query_text(
    message: Message,
    state: FSMContext,
    bot: Bot,
    list_categories: FromDishka[ListCategoriesForQueryUseCase],
) -> None:
    text = (message.text or "").strip()
    if len(text) < 2 or len(text) > 255:
        await message.answer(
            "❌ От 2 до 255 символов. Попробуй ещё раз или /cancel.",
        )
        return
    await state.update_data(query_text=text)

    buckets = await list_categories(text, limit=60)
    items = [(b.category_id, b.label, b.count, b.parent_label) for b in buckets]
    suffix = (
        f"Найдено <b>{len(items)}</b> категорий."
        if items
        else "Категории не найдены — будем искать по всему сайту."
    )
    await state.set_state(CreateQueryStates.waiting_for_category)
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=message,
        text=(
            f"📂 <b>Шаг 2/5</b>. По запросу <code>{text}</code>.\n"
            f"{suffix}\nВыбери категорию или «🌐 Все категории»."
        ),
        reply_markup=category_picker_keyboard(items, callback_prefix="newq:cat"),
    )


@router.callback_query(
    F.data.startswith("newq:cat:"),
    CreateQueryStates.waiting_for_category,
)
async def pick_category(callback: CallbackQuery, state: FSMContext) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    if raw == "any":
        await state.update_data(category_id=None, category_label=None)
    else:
        try:
            cat_id = int(raw)
        except ValueError:
            await callback.answer("Некорректная категория", show_alert=True)
            return
        label = _label_for_cat_from_kb(callback, cat_id, "newq:cat")
        await state.update_data(category_id=cat_id, category_label=label)

    await state.set_state(CreateQueryStates.waiting_for_price)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "💰 <b>Шаг 3/5</b>. Введи диапазон цены в BYN.\n"
            "Форматы: <code>100-2000</code>, <code>500-</code>, "
            "<code>-3000</code>.\n"
            "Или жми «⏭ Без фильтра цены». /cancel чтобы отменить.",
            reply_markup=skip_price_keyboard(callback_prefix="newq:price"),
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


async def _go_to_geo_step_after_price(
    *,
    state: FSMContext,
    bot: Bot,
    fallback: Message,
    list_geo: ListGeoNodesUseCase,
    price_min_byn: int | None,
    price_max_byn: int | None,
) -> None:
    """Persist the price in FSM state and render the flat geo picker."""
    await state.update_data(
        price_min_byn=price_min_byn,
        price_max_byn=price_max_byn,
    )
    nodes = await list_geo()
    options = _build_geo_options(nodes)
    await state.update_data(geo_options=options)
    await state.set_state(CreateQueryStates.waiting_for_geo)
    picker_items = [
        (_option_index_to_callback_id(i), label)
        for i, (_rgn, label) in enumerate(options)
    ]
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=fallback,
        text=(
            "🌍 <b>Шаг 4/5</b>. Где искать?\n"
            "Каждая область включает свой главный город."
        ),
        reply_markup=geo_picker_keyboard(picker_items, callback_prefix="newq:geo"),
    )


async def _go_to_title_only_step_after_geo(
    *,
    state: FSMContext,
    bot: Bot,
    fallback: Message,
    region_filter: str | None,
    geo_label: str | None,
) -> None:
    """Persist the geo choice and render the title-only picker (step 5/5)."""
    await state.update_data(
        region_filter=region_filter,
        geo_label=geo_label,
    )
    await state.set_state(CreateQueryStates.waiting_for_title_only)
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=fallback,
        text=(
            "🔍 <b>Шаг 5/5</b>. Где искать совпадение по тексту запроса?\n\n"
            "<b>🎯 Только в названии</b> — меньше шума, поймает ровно то, "
            "что в заголовке объявления.\n"
            "<b>🌐 Везде</b> — ищем и в названии, и в описании. Больше "
            "результатов, но и больше нерелевантных."
        ),
        reply_markup=title_only_picker_keyboard(callback_prefix="newq:title"),
    )


async def _finalize_new_query(
    *,
    state: FSMContext,
    bot: Bot,
    fallback: Message,
    user: UserDTO,
    create_query: CreateQueryUseCase,
    list_queries: ListUserQueriesUseCase,
    list_tiers: ListTiersUseCase,
    title_only: bool,
) -> None:
    data = await state.get_data()
    query_text: str | None = data.get("query_text")
    category_id: int | None = data.get("category_id")
    category_label: str | None = data.get("category_label")
    price_min_byn: int | None = data.get("price_min_byn")
    price_max_byn: int | None = data.get("price_max_byn")
    region_filter: str | None = data.get("region_filter")
    geo_label: str | None = data.get("geo_label")
    if not query_text:
        await state.clear()
        await fallback.answer("Сессия истекла. Начни заново.")
        return
    try:
        await create_query(
            user_id=user.id,
            query=query_text,
            category_id=category_id,
            category_label=category_label,
            price_min_byn=price_min_byn,
            price_max_byn=price_max_byn,
            region_filter=region_filter,
            geo_label=geo_label,
            title_only=title_only,
        )
    except QueryLimitReachedError:
        limit = await _user_query_limit(user, list_tiers)
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=fallback,
            text=(
                f"❌ Достигнут лимит запросов ({limit}). "
                "Удали один из существующих или оформи подписку."
            ),
        )
        await state.clear()
        return
    except QueryCreationRateLimitedError as e:
        seconds = max(int((e.retry_at - datetime.now(UTC)).total_seconds()), 1)
        wait = (
            f"{seconds // 60} мин {seconds % 60} сек"
            if seconds >= 60
            else f"{seconds} сек"
        )
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=fallback,
            text=(
                "⏳ Слишком много создаваний запросов за последние 5 минут.\n"
                f"Попробуй ещё через <b>{wait}</b>."
            ),
        )
        await state.clear()
        return
    except NoActiveSubscriptionError:
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=fallback,
            text=(
                "❌ Нет активной подписки и триал-период истёк.\n"
                "Открой меню «💎 Подписка» чтобы оформить."
            ),
        )
        await state.clear()
        return
    except UserBlockedError:
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=fallback,
            text="❌ Твой аккаунт заблокирован.",
        )
        await state.clear()
        return
    except DomainValidationError as e:
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=fallback,
            text=f"❌ Не удалось сохранить: {e}",
        )
        await state.clear()
        return

    queries = await list_queries(user_id=user.id)
    limit = await _user_query_limit(user, list_tiers)
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=fallback,
        text="✅ Запрос добавлен.\n\n" + format_queries(queries, limit),
        reply_markup=queries_list_keyboard(queries),
    )
    await state.clear()


@router.callback_query(
    F.data == "newq:price:skip",
    CreateQueryStates.waiting_for_price,
)
@inject
async def skip_price(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    list_geo: FromDishka[ListGeoNodesUseCase],
) -> None:
    if not isinstance(callback.message, Message):
        await callback.answer()
        return
    await _go_to_geo_step_after_price(
        state=state,
        bot=bot,
        fallback=callback.message,
        list_geo=list_geo,
        price_min_byn=None,
        price_max_byn=None,
    )
    await callback.answer()


@router.message(CreateQueryStates.waiting_for_price)
@inject
async def submit_price(
    message: Message,
    state: FSMContext,
    bot: Bot,
    list_geo: FromDishka[ListGeoNodesUseCase],
) -> None:
    try:
        lo_byn, hi_byn = _parse_price(message.text or "")
    except ValueError:
        await message.answer(
            "❌ Не понял диапазон. Примеры: <code>100-2000</code>, "
            "<code>500-</code>, <code>-3000</code>. Или жми «Без фильтра цены».",
        )
        return
    await _go_to_geo_step_after_price(
        state=state,
        bot=bot,
        fallback=message,
        list_geo=list_geo,
        price_min_byn=lo_byn * 100 if lo_byn is not None else None,
        price_max_byn=hi_byn * 100 if hi_byn is not None else None,
    )


@router.callback_query(
    F.data == "newq:geo:any",
    CreateQueryStates.waiting_for_geo,
)
async def newq_geo_any(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
) -> None:
    if not isinstance(callback.message, Message):
        await callback.answer()
        return
    await _go_to_title_only_step_after_geo(
        state=state,
        bot=bot,
        fallback=callback.message,
        region_filter=None,
        geo_label=None,
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("newq:geo:pick:"),
    CreateQueryStates.waiting_for_geo,
)
async def newq_geo_pick(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
) -> None:
    if not isinstance(callback.message, Message):
        await callback.answer()
        return
    try:
        idx = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Некорректный выбор", show_alert=True)
        return
    data = await state.get_data()
    options = data.get("geo_options") or []
    if idx < 0 or idx >= len(options):
        await callback.answer("Опция устарела, начни заново", show_alert=True)
        return
    rgn_value, label = options[idx]
    await _go_to_title_only_step_after_geo(
        state=state,
        bot=bot,
        fallback=callback.message,
        region_filter=rgn_value,
        geo_label=label,
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("newq:title:"),
    CreateQueryStates.waiting_for_title_only,
)
@inject
async def newq_title_only_pick(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    user: UserDTO,
    create_query: FromDishka[CreateQueryUseCase],
    list_queries: FromDishka[ListUserQueriesUseCase],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    if not isinstance(callback.message, Message):
        await callback.answer()
        return
    raw = (callback.data or "").split(":")[-1]
    title_only = raw == "1"
    await _finalize_new_query(
        state=state,
        bot=bot,
        fallback=callback.message,
        user=user,
        create_query=create_query,
        list_queries=list_queries,
        list_tiers=list_tiers,
        title_only=title_only,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("query:edit_text:"))
async def start_edit_text(callback: CallbackQuery, state: FSMContext) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    await state.set_state(EditQueryStates.waiting_for_text)
    await state.update_data(query_id=str(qid))
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "✏️ Отправь новый текст запроса.\n/cancel чтобы отменить.",
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.message(EditQueryStates.waiting_for_text)
@inject
async def submit_edit_text(
    message: Message,
    state: FSMContext,
    bot: Bot,
    user: UserDTO,
    update_text: FromDishka[UpdateQueryTextUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    text = (message.text or "").strip()
    if len(text) < 2 or len(text) > 255:
        await message.answer("❌ От 2 до 255 символов. Попробуй ещё раз или /cancel.")
        return
    data = await state.get_data()
    raw_qid = data.get("query_id")
    if not raw_qid:
        await state.clear()
        await message.answer("Сессия истекла. Открой запрос заново.")
        return
    qid = UUID(raw_qid)
    try:
        await update_text(user_id=user.id, query_id=qid, new_text=text)
    except QueryNotFoundError:
        await state.clear()
        await _edit_or_send(
            state=state, bot=bot, fallback=message, text="❌ Запрос не найден."
        )
        return
    except NoActiveSubscriptionError:
        await state.clear()
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=message,
            text=(
                "❌ Подписка закончилась — редактирование недоступно.\n"
                "Открой меню «💎 Подписка» чтобы продлить."
            ),
        )
        return
    except DomainValidationError as e:
        await message.answer(f"❌ {e}")
        return

    q = await get_query(user_id=user.id, query_id=qid)
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=message,
        text="✅ Текст обновлён.\n\n" + format_query_detail(q),
        reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
    )
    await state.clear()


@router.callback_query(F.data.startswith("query:edit_cat:"))
@inject
async def start_edit_category(
    callback: CallbackQuery,
    state: FSMContext,
    user: UserDTO,
    get_query: FromDishka[GetUserQueryUseCase],
    list_categories: FromDishka[ListCategoriesForQueryUseCase],
) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    try:
        q = await get_query(user_id=user.id, query_id=qid)
    except QueryNotFoundError:
        await callback.answer("Запрос не найден", show_alert=True)
        return
    await state.set_state(EditQueryStates.waiting_for_category)
    await state.update_data(query_id=str(qid))

    buckets = await list_categories(q.query, limit=60)
    items = [(b.category_id, b.label, b.count, b.parent_label) for b in buckets]
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            f"📂 Выбери новую категорию для <code>{q.query}</code> "
            "или «🌐 Все категории».\n/cancel чтобы отменить.",
            reply_markup=category_picker_keyboard(items, callback_prefix="editq:cat"),
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.callback_query(
    F.data.startswith("editq:cat:"),
    EditQueryStates.waiting_for_category,
)
@inject
async def submit_edit_category(
    callback: CallbackQuery,
    state: FSMContext,
    user: UserDTO,
    set_category: FromDishka[SetQueryCategoryUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    data = await state.get_data()
    raw_qid = data.get("query_id")
    if not raw_qid:
        await state.clear()
        await callback.answer("Сессия истекла", show_alert=True)
        return
    qid = UUID(raw_qid)
    if raw == "any":
        cat_id: int | None = None
        cat_label: str | None = None
    else:
        try:
            cat_id = int(raw)
        except ValueError:
            await callback.answer("Некорректная категория", show_alert=True)
            return
        cat_label = _label_for_cat_from_kb(callback, cat_id, "editq:cat")
    try:
        await set_category(
            user_id=user.id,
            query_id=qid,
            category_id=cat_id,
            category_label=cat_label,
        )
    except QueryNotFoundError:
        await state.clear()
        await callback.answer("Запрос не найден", show_alert=True)
        return
    except NoActiveSubscriptionError:
        await state.clear()
        if isinstance(callback.message, Message):
            await callback.message.edit_text(
                "❌ Подписка закончилась — редактирование недоступно.\n"
                "Открой меню «💎 Подписка» чтобы продлить.",
            )
        await callback.answer()
        return

    q = await get_query(user_id=user.id, query_id=qid)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "✅ Категория обновлена.\n\n" + format_query_detail(q),
            reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
        )
    await state.clear()
    await callback.answer()


@router.callback_query(F.data.startswith("query:edit_price:"))
async def start_edit_price(callback: CallbackQuery, state: FSMContext) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    await state.set_state(EditQueryStates.waiting_for_price)
    await state.update_data(query_id=str(qid))
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "💰 Введи новый диапазон цены в BYN.\n"
            "Форматы: <code>100-2000</code>, <code>500-</code>, "
            "<code>-3000</code>. Или жми «⏭ Без фильтра цены». /cancel чтобы отменить.",
            reply_markup=skip_price_keyboard(callback_prefix="editq:price"),
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


async def _apply_edit_price(
    *,
    state: FSMContext,
    bot: Bot,
    fallback: Message,
    user: UserDTO,
    set_price: SetQueryPriceUseCase,
    get_query: GetUserQueryUseCase,
    price_min_byn: int | None,
    price_max_byn: int | None,
) -> None:
    data = await state.get_data()
    raw_qid = data.get("query_id")
    if not raw_qid:
        await state.clear()
        await fallback.answer("Сессия истекла. Открой запрос заново.")
        return
    qid = UUID(raw_qid)
    try:
        await set_price(
            user_id=user.id,
            query_id=qid,
            price_min_byn=price_min_byn,
            price_max_byn=price_max_byn,
        )
    except QueryNotFoundError:
        await state.clear()
        await _edit_or_send(
            state=state, bot=bot, fallback=fallback, text="❌ Запрос не найден."
        )
        return
    except NoActiveSubscriptionError:
        await state.clear()
        await _edit_or_send(
            state=state,
            bot=bot,
            fallback=fallback,
            text=(
                "❌ Подписка закончилась — редактирование недоступно.\n"
                "Открой меню «💎 Подписка» чтобы продлить."
            ),
        )
        return
    except DomainValidationError as e:
        await fallback.answer(f"❌ {e}")
        return
    q = await get_query(user_id=user.id, query_id=qid)
    await _edit_or_send(
        state=state,
        bot=bot,
        fallback=fallback,
        text="✅ Цена обновлена.\n\n" + format_query_detail(q),
        reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
    )
    await state.clear()


@router.callback_query(
    F.data == "editq:price:skip",
    EditQueryStates.waiting_for_price,
)
@inject
async def edit_skip_price(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    user: UserDTO,
    set_price: FromDishka[SetQueryPriceUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    if not isinstance(callback.message, Message):
        await callback.answer()
        return
    await _apply_edit_price(
        state=state,
        bot=bot,
        fallback=callback.message,
        user=user,
        set_price=set_price,
        get_query=get_query,
        price_min_byn=None,
        price_max_byn=None,
    )
    await callback.answer()


@router.message(EditQueryStates.waiting_for_price)
@inject
async def edit_submit_price(
    message: Message,
    state: FSMContext,
    bot: Bot,
    user: UserDTO,
    set_price: FromDishka[SetQueryPriceUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    try:
        lo_byn, hi_byn = _parse_price(message.text or "")
    except ValueError:
        await message.answer(
            "❌ Не понял диапазон. Примеры: <code>100-2000</code>, "
            "<code>500-</code>, <code>-3000</code>.",
        )
        return
    await _apply_edit_price(
        state=state,
        bot=bot,
        fallback=message,
        user=user,
        set_price=set_price,
        get_query=get_query,
        price_min_byn=lo_byn * 100 if lo_byn is not None else None,
        price_max_byn=hi_byn * 100 if hi_byn is not None else None,
    )


@router.callback_query(F.data.startswith("query:edit_geo:"))
@inject
async def start_edit_geo(
    callback: CallbackQuery,
    state: FSMContext,
    list_geo: FromDishka[ListGeoNodesUseCase],
) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    nodes = await list_geo()
    options = _build_geo_options(nodes)
    await state.set_state(EditQueryStates.waiting_for_geo)
    await state.update_data(query_id=str(qid), geo_options=options)
    picker_items = [
        (_option_index_to_callback_id(i), label)
        for i, (_rgn, label) in enumerate(options)
    ]
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "🌍 Где искать? «Вся Беларусь» — без фильтра.\n/cancel чтобы отменить.",
            reply_markup=geo_picker_keyboard(picker_items, callback_prefix="editq:geo"),
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.callback_query(
    F.data == "editq:geo:any",
    EditQueryStates.waiting_for_geo,
)
@inject
async def edit_geo_any(
    callback: CallbackQuery,
    state: FSMContext,
    user: UserDTO,
    set_geo: FromDishka[SetQueryGeoUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    await _apply_edit_geo(
        callback=callback,
        state=state,
        user=user,
        set_geo=set_geo,
        get_query=get_query,
        region_filter=None,
        geo_label=None,
    )


@router.callback_query(
    F.data.startswith("editq:geo:pick:"),
    EditQueryStates.waiting_for_geo,
)
@inject
async def edit_geo_pick(
    callback: CallbackQuery,
    state: FSMContext,
    user: UserDTO,
    set_geo: FromDishka[SetQueryGeoUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    try:
        idx = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Некорректный выбор", show_alert=True)
        return
    data = await state.get_data()
    options = data.get("geo_options") or []
    if idx < 0 or idx >= len(options):
        await callback.answer("Опция устарела, открой заново", show_alert=True)
        return
    rgn_value, label = options[idx]
    await _apply_edit_geo(
        callback=callback,
        state=state,
        user=user,
        set_geo=set_geo,
        get_query=get_query,
        region_filter=rgn_value,
        geo_label=label,
    )


async def _apply_edit_geo(
    *,
    callback: CallbackQuery,
    state: FSMContext,
    user: UserDTO,
    set_geo: SetQueryGeoUseCase,
    get_query: GetUserQueryUseCase,
    region_filter: str | None,
    geo_label: str | None,
) -> None:
    data = await state.get_data()
    raw_qid = data.get("query_id")
    if not raw_qid:
        await state.clear()
        await callback.answer("Сессия истекла", show_alert=True)
        return
    qid = UUID(raw_qid)
    try:
        await set_geo(
            user_id=user.id,
            query_id=qid,
            region_filter=region_filter,
            geo_label=geo_label,
        )
    except QueryNotFoundError:
        await state.clear()
        await callback.answer("Запрос не найден", show_alert=True)
        return
    except NoActiveSubscriptionError:
        await state.clear()
        if isinstance(callback.message, Message):
            await callback.message.edit_text(
                "❌ Подписка закончилась — редактирование недоступно.",
            )
        await callback.answer()
        return

    q = await get_query(user_id=user.id, query_id=qid)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "✅ Гео обновлено.\n\n" + format_query_detail(q),
            reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
        )
    await state.clear()
    await callback.answer()


@router.callback_query(F.data.startswith("query:edit_title_only:"))
async def start_edit_title_only(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    await state.set_state(EditQueryStates.waiting_for_title_only)
    await state.update_data(query_id=str(qid))
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "🔍 Где искать совпадение по тексту запроса?\n\n"
            "<b>🎯 Только в названии</b> — меньше шума, поймает ровно то, "
            "что в заголовке.\n"
            "<b>🌐 Везде</b> — ищем и в названии, и в описании. Больше "
            "результатов, но и больше нерелевантных.\n\n"
            "/cancel чтобы отменить.",
            reply_markup=title_only_picker_keyboard(callback_prefix="editq:title"),
        )
        await _store_anchor(state, callback.message)
    await callback.answer()


@router.callback_query(
    F.data.startswith("editq:title:"),
    EditQueryStates.waiting_for_title_only,
)
@inject
async def submit_edit_title_only(
    callback: CallbackQuery,
    state: FSMContext,
    user: UserDTO,
    set_title_only: FromDishka[SetQueryTitleOnlyUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    raw = (callback.data or "").split(":")[-1]
    title_only = raw == "1"
    data = await state.get_data()
    raw_qid = data.get("query_id")
    if not raw_qid:
        await state.clear()
        await callback.answer("Сессия истекла", show_alert=True)
        return
    qid = UUID(raw_qid)
    try:
        await set_title_only(
            user_id=user.id,
            query_id=qid,
            title_only=title_only,
        )
    except QueryNotFoundError:
        await state.clear()
        await callback.answer("Запрос не найден", show_alert=True)
        return
    except NoActiveSubscriptionError:
        await state.clear()
        if isinstance(callback.message, Message):
            await callback.message.edit_text(
                "❌ Подписка закончилась — редактирование недоступно.",
            )
        await callback.answer()
        return

    q = await get_query(user_id=user.id, query_id=qid)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "✅ Настройка поиска обновлена.\n\n" + format_query_detail(q),
            reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
        )
    await state.clear()
    await callback.answer()


@router.callback_query(F.data.startswith("query:toggle_active:"))
@inject
async def toggle_query_active(
    callback: CallbackQuery,
    user: UserDTO,
    set_active: FromDishka[SetQueryActiveUseCase],
    get_query: FromDishka[GetUserQueryUseCase],
) -> None:
    """Flip ``is_active`` on this query and re-render the card.

    Single-tap toggle (no FSM needed). Reads current state from the DB
    so concurrent clicks from two devices can't drift out of sync.
    """
    raw = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        qid = UUID(raw)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    try:
        current = await get_query(user_id=user.id, query_id=qid)
    except QueryNotFoundError:
        await callback.answer("Запрос не найден", show_alert=True)
        return
    try:
        await set_active(
            user_id=user.id,
            query_id=qid,
            is_active=not current.is_active,
        )
    except NoActiveSubscriptionError:
        if isinstance(callback.message, Message):
            await callback.message.edit_text(
                "❌ Подписка закончилась — управление парсингом недоступно.",
            )
        await callback.answer()
        return

    q = await get_query(user_id=user.id, query_id=qid)
    status_msg = "⏸ Парсинг выключен." if not q.is_active else "▶️ Парсинг включён."
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            f"{status_msg}\n\n" + format_query_detail(q),
            reply_markup=query_detail_keyboard(q.id, is_active=q.is_active),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("query:delete:"))
async def ask_delete_confirmation(callback: CallbackQuery) -> None:
    raw_id = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        query_id = UUID(raw_id)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "Удалить этот запрос?",
            reply_markup=confirm_delete_keyboard(query_id),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("query:delete_confirm:"))
@inject
async def confirm_delete(
    callback: CallbackQuery,
    user: UserDTO,
    delete_query: FromDishka[DeleteQueryUseCase],
    list_queries: FromDishka[ListUserQueriesUseCase],
    list_tiers: FromDishka[ListTiersUseCase],
) -> None:
    raw_id = (callback.data or "").split(":", maxsplit=2)[-1]
    try:
        query_id = UUID(raw_id)
    except ValueError:
        await callback.answer("Некорректный запрос", show_alert=True)
        return
    try:
        await delete_query(user_id=user.id, query_id=query_id)
    except QueryNotFoundError:
        await callback.answer("Запрос уже удалён", show_alert=True)

    queries = await list_queries(user_id=user.id)
    limit = await _user_query_limit(user, list_tiers)
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            "🗑 Удалено.\n\n" + format_queries(queries, limit),
            reply_markup=queries_list_keyboard(queries),
        )
    await callback.answer()
