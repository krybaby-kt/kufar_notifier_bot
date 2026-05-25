from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.dtos.tier import TierDTO
from kufar_notifier_bot.application.dtos.user import UserDTO

MINSK_TZ = ZoneInfo("Europe/Minsk")


def format_dt(dt: datetime) -> str:
    """Format a timezone-aware datetime in Minsk local time, RU-style."""
    return dt.astimezone(MINSK_TZ).strftime("%d.%m.%Y %H:%M")


def format_parse_frequency(seconds: int) -> str:
    """Human-friendly «how often the parser ticks for this tier».

    Examples:
      15  -> "раз в 15 сек"
      60  -> "раз в 1 мин"
      120 -> "раз в 2 мин"
    """
    if seconds >= 60 and seconds % 60 == 0:
        return f"раз в {seconds // 60} мин"
    return f"раз в {seconds} сек"


TELEGRAM_MAX_MESSAGE_LENGTH = 4000


def chunk_message(text: str, limit: int = TELEGRAM_MAX_MESSAGE_LENGTH) -> list[str]:
    """Split ``text`` into pieces fitting within ``limit`` chars, on line boundaries.

    Single lines that exceed ``limit`` are emitted as-is — domain validation
    keeps every line short enough that this branch is unreachable today.
    """
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in text.split("\n"):
        added_len = len(line) + (1 if current else 0)
        if current and current_len + added_len > limit:
            chunks.append("\n".join(current))
            current = [line]
            current_len = len(line)
        else:
            current.append(line)
            current_len += added_len
    if current:
        chunks.append("\n".join(current))
    return chunks


def render_username(user: UserDTO) -> str:
    """Telegram-style display: ``@name (id)`` or ``unknown (id)`` when no username."""
    name = f"@{user.username}" if user.username else "unknown"
    return f"{name} (<code>{user.id}</code>)"


def format_query_detail(q: QueryDTO) -> str:
    """Render a single saved query with all of its filters explicit."""
    cat = q.category_label or "🌐 любая"
    geo = q.geo_label or "🌍 вся Беларусь"
    if q.price_min_byn is not None or q.price_max_byn is not None:
        lo = q.price_min_byn // 100 if q.price_min_byn is not None else None
        hi = q.price_max_byn // 100 if q.price_max_byn is not None else None
        if lo is not None and hi is not None:
            price = f"{lo}–{hi} BYN"
        elif lo is not None:
            price = f"от {lo} BYN"
        elif hi is not None:
            price = f"до {hi} BYN"
        else:
            price = "—"
    else:
        price = "не задана"
    where = "🎯 только в названии" if q.title_only else "🌐 везде"
    status = "▶️ включён" if q.is_active else "⏸ выключен"
    return (
        "🔎 <b>Карточка запроса</b>\n\n"
        f"<b>Текст:</b> <code>{q.query}</code>\n"
        f"<b>Категория:</b> {cat}\n"
        f"<b>Цена:</b> {price}\n"
        f"<b>Гео:</b> {geo}\n"
        f"<b>Где искать:</b> {where}\n"
        f"<b>Парсинг:</b> {status}\n"
        f"<b>Создан:</b> {format_dt(q.created_at)}\n\n"
        "Что хочешь изменить?"
    )


def render_query_filters(q: QueryDTO) -> str:
    """One-line filter summary for a saved query.

    Always includes a «где искать» marker so the user sees the
    title-only setting at a glance — it's a real query-narrowing
    filter, not a default-only knob to hide.
    """
    parts: list[str] = []
    if q.category_label:
        parts.append(q.category_label)
    if q.price_min_byn is not None or q.price_max_byn is not None:
        lo = q.price_min_byn // 100 if q.price_min_byn is not None else None
        hi = q.price_max_byn // 100 if q.price_max_byn is not None else None
        if lo is not None and hi is not None:
            parts.append(f"{lo}–{hi} BYN")
        elif lo is not None:
            parts.append(f"от {lo} BYN")
        elif hi is not None:
            parts.append(f"до {hi} BYN")
    if q.geo_label:
        parts.append(q.geo_label)
    parts.append("🎯 только в названии" if q.title_only else "🌐 везде")
    # «Включён» — это норма, не загромождаем им список. «Выключен» —
    # выделяем, чтобы пользователь сразу заметил «почему ничего не приходит».
    if not q.is_active:
        parts.append("⏸ выключен")
    return " · ".join(parts)


def format_profile(
    user: UserDTO,
    query_count: int,
    limit: int,
    *,
    parse_interval_seconds: int | None = None,
) -> str:
    now = datetime.now(UTC)
    paid_active = (
        user.subscription_tier
        and user.subscription_paid_until
        and user.subscription_paid_until >= now
    )
    trial_active = (
        user.trial_until is not None and user.trial_until >= now and not paid_active
    )
    if paid_active:
        assert user.subscription_paid_until is not None
        sub = (
            f"✅ <b>{user.subscription_tier}</b> — до "
            f"{format_dt(user.subscription_paid_until)}"
        )
    elif trial_active:
        assert user.trial_until is not None
        sub = f"🎁 Триал (VIP) — до {format_dt(user.trial_until)}"
    else:
        sub = "❌ Не активна"
    username_line = f"@{user.username}" if user.username else "<i>не указан</i>"
    lines = [
        "<b>👤 Профиль</b>",
        "",
        f"<b>ID:</b> <code>{user.id}</code>",
        f"<b>Username:</b> {username_line}",
        f"<b>Подписка:</b> {sub}",
        f"<b>Запросов:</b> {query_count}/{limit}",
    ]
    if parse_interval_seconds is not None:
        lines.append(
            f"<b>Парсинг:</b> {format_parse_frequency(parse_interval_seconds)}",
        )
    return "\n".join(lines) + "\n"


def format_tiers_table(tiers: list[TierDTO], support_contact: str) -> str:
    if not tiers:
        return (
            "💎 <b>Подписка</b>\n\n"
            "Тарифы пока не настроены. Свяжись с поддержкой: "
            f"{support_contact}"
        )
    lines = [
        "💎 <b>Подписка</b>",
        "",
        "Активные тарифы (срок действия: <b>30 дней</b>):",
        "",
    ]
    for t in tiers:
        rub = t.price_byn / 100
        if t.parse_interval_seconds >= 60 and t.parse_interval_seconds % 60 == 0:
            freq = f"раз в {t.parse_interval_seconds // 60} мин"
        else:
            freq = f"раз в {t.parse_interval_seconds} сек"
        lines.append(
            f"• <b>{t.name}</b> — {t.query_limit} запрос(ов), {freq}"
            f" — <b>{rub:.2f} BYN</b>",
        )
    lines.append("")
    lines.append(
        "🎁 Новым пользователям — <b>1 день триала на тарифе VIP</b> бесплатно.",
    )
    lines.append("")
    lines.append(f"Для оплаты пиши в поддержку: {support_contact}")
    return "\n".join(lines)


def format_queries(queries: list[QueryDTO], limit: int) -> str:
    if not queries:
        return (
            "🔎 <b>Твои запросы</b>\n\n"
            "У тебя пока нет запросов.\n"
            f"Лимит: 0/{limit}\n\n"
            "Нажми «➕ Добавить запрос» чтобы создать новый."
        )
    lines: list[str] = []
    for i, q in enumerate(queries, start=1):
        filters = render_query_filters(q)
        suffix = f" · <i>{filters}</i>" if filters else ""
        lines.append(f"{i}. <code>{q.query}</code>{suffix}")
    return (
        f"🔎 <b>Твои запросы ({len(queries)}/{limit})</b>\n\n"
        + "\n".join(lines)
        + "\n\nНажми на запрос, чтобы удалить его."
    )


def _user_access_summary(u: UserDTO) -> str:
    """Compact description of the user's active access: tier + until.

    Paid subscription wins over trial; if neither is active we show «—»
    (the list is supposed to only contain users with active access, but
    we don't trust that to filter perfectly).
    """
    now = datetime.now(UTC)
    paid_active = (
        u.subscription_tier
        and u.subscription_paid_until is not None
        and u.subscription_paid_until >= now
    )
    if paid_active:
        assert u.subscription_paid_until is not None
        return f"<b>{u.subscription_tier}</b> до {format_dt(u.subscription_paid_until)}"
    if u.trial_until is not None and u.trial_until >= now:
        return f"🎁 Триал (VIP) до {format_dt(u.trial_until)}"
    return "—"


def format_subscribers(users: list[UserDTO]) -> str:
    if not users:
        return "Подписчиков нет."
    lines = ["<b>Подписчики:</b>"]
    for u in users:
        lines.append(f"• {render_username(u)} → {_user_access_summary(u)}")
    return "\n".join(lines)


def format_all_queries(items: list[tuple[QueryDTO, UserDTO]]) -> str:
    if not items:
        return "Запросов нет."
    lines = ["<b>Все запросы:</b>"]
    for q, owner in items:
        filters = render_query_filters(q)
        suffix = f" <i>[{filters}]</i>" if filters else ""
        lines.append(
            f"• <code>{q.query}</code>{suffix} — {render_username(owner)}",
        )
    return "\n".join(lines)
