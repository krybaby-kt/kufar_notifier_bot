from uuid import UUID

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from kufar_notifier_bot.application.dtos.query import QueryDTO

MAIN_MENU_PROFILE = "👤 Профиль"
MAIN_MENU_QUERIES = "🔎 Запросы"
MAIN_MENU_SUBSCRIPTION = "💎 Подписка"
MAIN_MENU_ADMIN = "🛠 Админ меню"


def main_menu(*, is_admin: bool = False) -> ReplyKeyboardMarkup:
    keyboard: list[list[KeyboardButton]] = [
        [
            KeyboardButton(text=MAIN_MENU_PROFILE),
            KeyboardButton(text=MAIN_MENU_QUERIES),
        ],
        [KeyboardButton(text=MAIN_MENU_SUBSCRIPTION)],
    ]
    if is_admin:
        keyboard.append([KeyboardButton(text=MAIN_MENU_ADMIN)])
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def category_picker_keyboard(
    buckets: list[tuple[int, str, int, str | None]],
    *,
    callback_prefix: str = "newq:cat",
) -> InlineKeyboardMarkup:
    """Build a grouped category picker for the create-query FSM.

    Each item is ``(cat_id, label, count, parent_label)``. Items are expected
    to already be sorted so that all categories of the same parent are
    adjacent. The layout:

      ─ Parent group A ─
      [child1 (15)]  [child2 (3)]
      [child3 (2)]
      ─ Parent group B ─
      [child4 (40)]  [child5 (1)]
      ...
      [🌐 Все категории]
    """
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="🌐 Все категории",
                callback_data=f"{callback_prefix}:any",
            ),
        ],
    ]
    current_parent: object = object()
    pair: list[InlineKeyboardButton] = []

    def flush_pair() -> None:
        nonlocal pair
        if pair:
            rows.append(pair)
            pair = []

    for cat_id, label, count, parent_label in buckets:
        if parent_label != current_parent:
            flush_pair()
            current_parent = parent_label
            header_text = f"━━ {parent_label} ━━" if parent_label else "━━ Прочее ━━"
            rows.append(
                [
                    InlineKeyboardButton(
                        text=header_text,
                        callback_data="noop",
                    ),
                ],
            )
        pair.append(
            InlineKeyboardButton(
                text=f"{label} ({count})",
                callback_data=f"{callback_prefix}:{cat_id}",
            ),
        )
        if len(pair) == 2:
            flush_pair()
    flush_pair()

    return InlineKeyboardMarkup(inline_keyboard=rows)


def skip_price_keyboard(
    *,
    callback_prefix: str = "newq:price",
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⏭ Без фильтра цены",
                    callback_data=f"{callback_prefix}:skip",
                ),
            ],
        ],
    )


def title_only_picker_keyboard(
    *,
    callback_prefix: str,
) -> InlineKeyboardMarkup:
    """Two-button picker: «🎯 Только в названии» vs «🌐 Везде».

    Used in both the create-query FSM (step 5/5) and the edit flow.
    The picker is symmetrical — both options are equally legitimate;
    we don't pre-select a default since the FSM caller decides.
    Callback data: ``<prefix>:1`` (title only) or ``<prefix>:0`` (всё).
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎯 Только в названии",
                    callback_data=f"{callback_prefix}:1",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🌐 Везде (название + описание)",
                    callback_data=f"{callback_prefix}:0",
                ),
            ],
        ],
    )


def geo_picker_keyboard(
    options: list[tuple[str, str]],
    *,
    callback_prefix: str,
) -> InlineKeyboardMarkup:
    """Flat geo picker: «Вся Беларусь» + N oblasts on one screen.

    Each item is ``(option_id, label)`` — ``option_id`` is whatever the
    caller wants to receive in the callback (we use the index into the
    options list, since the actual ``region_filter`` value is fetched
    server-side from FSM state).
    """
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="🌍 Вся Беларусь",
                callback_data=f"{callback_prefix}:any",
            ),
        ],
    ]
    pair: list[InlineKeyboardButton] = []
    for option_id, label in options:
        pair.append(
            InlineKeyboardButton(
                text=label,
                callback_data=f"{callback_prefix}:pick:{option_id}",
            ),
        )
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def query_detail_keyboard(
    query_id: UUID,
    *,
    is_active: bool = True,
) -> InlineKeyboardMarkup:
    """Buttons under a single-query view: edit each field / pause / delete / back.

    The pause/resume button is dynamic: shows «⏸ Выключить парсинг»
    when the query is currently active, «▶️ Включить парсинг» when on
    pause. Same callback prefix — the handler reads current state from
    the DB rather than embedding it in the callback data.
    """
    toggle_text = (
        "⏸ Выключить парсинг" if is_active else "▶️ Включить парсинг"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✏️ Текст",
                    callback_data=f"query:edit_text:{query_id}",
                ),
                InlineKeyboardButton(
                    text="📂 Категория",
                    callback_data=f"query:edit_cat:{query_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="💰 Цена",
                    callback_data=f"query:edit_price:{query_id}",
                ),
                InlineKeyboardButton(
                    text="🌍 Гео",
                    callback_data=f"query:edit_geo:{query_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔍 Где искать",
                    callback_data=f"query:edit_title_only:{query_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=toggle_text,
                    callback_data=f"query:toggle_active:{query_id}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🗑 Удалить",
                    callback_data=f"query:delete:{query_id}",
                ),
                InlineKeyboardButton(
                    text="↩️ К списку",
                    callback_data="query:list",
                ),
            ],
        ],
    )


def queries_list_keyboard(queries: list[QueryDTO]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for i, q in enumerate(queries, start=1):
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{i}. 🔎 {q.query}",
                    callback_data=f"query:open:{q.id}",
                ),
            ],
        )
    rows.append(
        [InlineKeyboardButton(text="➕ Добавить запрос", callback_data="query:new")],
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_delete_keyboard(query_id: UUID) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Удалить",
                    callback_data=f"query:delete_confirm:{query_id}",
                ),
                InlineKeyboardButton(text="↩️ Отмена", callback_data="query:list"),
            ],
        ],
    )


def back_to_queries_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="↩️ К запросам", callback_data="query:list")],
        ],
    )


def subscription_keyboard(support_contact: str) -> InlineKeyboardMarkup:
    handle = support_contact.lstrip("@")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"💬 Написать в поддержку ({support_contact})",
                    url=f"https://t.me/{handle}",
                ),
            ],
        ],
    )


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💎 Выдать подписку",
                    callback_data="admin:grant",
                ),
                InlineKeyboardButton(
                    text="🚫 Забрать подписку",
                    callback_data="admin:revoke",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⚙️ Условия подписок",
                    callback_data="admin:tiers",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="👥 Подписчики",
                    callback_data="admin:subs",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📝 Все запросы",
                    callback_data="admin:queries",
                ),
            ],
        ],
    )


def revoke_confirm_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚫 Да, забрать",
                    callback_data=f"admin:revoke_confirm:{user_id}",
                ),
                InlineKeyboardButton(
                    text="↩️ Назад",
                    callback_data="admin:back",
                ),
            ],
        ],
    )


def tier_picker_keyboard(tier_names: list[str], *, prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=name, callback_data=f"{prefix}:{name}")]
            for name in tier_names
        ]
        + [
            [
                InlineKeyboardButton(
                    text="↩️ Назад",
                    callback_data="admin:back",
                ),
            ],
        ],
    )


def back_to_admin_menu_keyboard() -> InlineKeyboardMarkup:
    """Single-row footer keyboard used on terminal admin screens."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="↩️ В админ меню",
                    callback_data="admin:back",
                ),
            ],
        ],
    )


def tier_field_keyboard(tier_name: str) -> InlineKeyboardMarkup:
    """Buttons under a single-tier detail view: edit each field."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔢 Лимит запросов",
                    callback_data=f"admin:tier_edit:{tier_name}:query_limit",
                ),
                InlineKeyboardButton(
                    text="⏱ Интервал (сек)",
                    callback_data=f"admin:tier_edit:{tier_name}:interval",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="💵 Цена (BYN)",
                    callback_data=f"admin:tier_edit:{tier_name}:price",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="↩️ К списку тарифов",
                    callback_data="admin:tiers",
                ),
            ],
        ],
    )
