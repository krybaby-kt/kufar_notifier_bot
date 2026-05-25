import asyncio
from html import escape
from typing import final

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InputMediaPhoto
import structlog

from kufar_notifier_bot.application.dtos.kufar_item import KufarItemDTO
from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.interfaces.notifier import ItemNotifierProtocol
from kufar_notifier_bot.presentation.bot.formatters import format_dt

logger = structlog.get_logger(__name__)

_DESC_MAX = 600
_MEDIA_GROUP_MAX = 10

_Job = tuple[int, QueryDTO, list[KufarItemDTO], int | None]


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _format_batch_header(
    query: QueryDTO,
    *,
    items_count: int,
    query_index: int | None = None,
) -> str:
    """Compose the «🔔 N новых» header with the full query context.

    Always shows category/price/geo with explicit defaults («любая»,
    «не задана», «Вся Беларусь») so the user sees the full query state
    even when a filter is unset, not just whichever ones happened to
    be configured. ``query_index`` (1-based) prepends a «🔢 Запрос #N»
    line that matches the numbering in the «Твои запросы» menu.
    """
    if query.price_min_byn is not None or query.price_max_byn is not None:
        lo = query.price_min_byn // 100 if query.price_min_byn is not None else None
        hi = query.price_max_byn // 100 if query.price_max_byn is not None else None
        if lo is not None and hi is not None:
            price = f"{lo}–{hi} BYN"
        elif lo is not None:
            price = f"от {lo} BYN"
        elif hi is not None:
            price = f"до {hi} BYN"
        else:
            price = "не задана"
    else:
        price = "не задана"

    category = escape(query.category_label) if query.category_label else "любая"
    geo = escape(query.geo_label) if query.geo_label else "Вся Беларусь"
    where = "🎯 только в названии" if query.title_only else "🌐 везде"

    lines = [
        f"🔔 <b>{items_count}</b> новых по запросу <code>{escape(query.query)}</code>",
        "",
    ]
    if query_index is not None:
        lines.append(f"🔢 <b>Запрос #{query_index}</b>")
    lines.append(f"📂 <b>{category}</b>")
    lines.append(f"💰 <b>{price}</b>")
    lines.append(f"📍 <b>{geo}</b>")
    lines.append(f"🔍 <b>{where}</b>")
    return "\n".join(lines)


def _format_price_byn(kopecks: int) -> str:
    """Render a BYN price stored in копейках.

    No fractional part when кopecks are zero (``150000`` → ``"1500"``),
    otherwise two decimals (``150050`` → ``"1500.50"``).
    """
    if kopecks % 100 == 0:
        return str(kopecks // 100)
    return f"{kopecks / 100:.2f}"


def _format_item_caption(item: KufarItemDTO) -> str:
    """Build the caption shown for every notification — never uses inline buttons,
    only an inline HTML link to the ad.
    """
    subject = escape(item.subject)
    parts = [f"<b>{subject}</b>"]

    flags: list[str] = []
    if item.price_byn and item.negotiable:
        flags.append("торг")
    if item.exchange_possible:
        flags.append("обмен")
    flags_suffix = f" · {' · '.join(flags)}" if flags else ""

    meta_lines: list[str] = []
    if item.price_byn is not None:
        if item.price_byn == 0:
            extra = " · обмен" if item.exchange_possible else ""
            meta_lines.append(f"💰 <b>Договорная</b>{extra}")
        else:
            meta_lines.append(
                f"💰 <b>{_format_price_byn(item.price_byn)} BYN</b>{flags_suffix}",
            )
    if item.location:
        meta_lines.append(f"📍 <b>{escape(item.location)}</b>")
    phone_text = "Скрыт" if item.phone_hidden else "Доступен"
    meta_lines.append(f"📞 <b>{phone_text}</b>")
    if item.list_time is not None:
        meta_lines.append(f"🕒 <b>{format_dt(item.list_time)}</b>")
    if meta_lines:
        parts.append("<blockquote>" + "\n".join(meta_lines) + "</blockquote>")

    if item.description:
        body = _truncate(item.description, _DESC_MAX)
        parts.append("")
        parts.append(escape(body))
    parts.append("")
    parts.append(f'🔗 <a href="{escape(item.link)}">Открыть на Kufar</a>')
    return "\n".join(parts)


@final
class AiogramItemNotifier(ItemNotifierProtocol):
    """Sequential notifier with an internal FIFO queue.

    ``notify(...)`` enqueues a batch and returns immediately. A single
    background worker drains the queue one job at a time — guaranteeing
    that every message of one (user, query) batch is delivered before any
    message of the next batch starts.
    """

    def __init__(self, *, bot: Bot) -> None:
        self._bot = bot
        self._queue: asyncio.Queue[_Job] = asyncio.Queue()
        self._worker_task: asyncio.Task[None] | None = None

    async def notify(
        self,
        *,
        user_id: int,
        query: QueryDTO,
        items: list[KufarItemDTO],
        query_index: int | None = None,
    ) -> None:
        if not items:
            return
        await self._queue.put((user_id, query, items, query_index))
        self._ensure_worker()

    def _ensure_worker(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(
                self._worker_loop(),
                name="notifier-worker",
            )

    async def _worker_loop(self) -> None:
        while True:
            user_id, query, items, query_index = await self._queue.get()
            try:
                await self._send_batch(user_id, query, items, query_index)
            except Exception:
                logger.exception(
                    "notifier worker job failed",
                    user_id=user_id,
                    query=query.query,
                )
            finally:
                self._queue.task_done()

    async def _send_batch(
        self,
        user_id: int,
        query: QueryDTO,
        items: list[KufarItemDTO],
        query_index: int | None,
    ) -> None:
        header = _format_batch_header(
            query,
            items_count=len(items),
            query_index=query_index,
        )
        try:
            await self._bot.send_message(user_id, header)
        except TelegramAPIError:
            logger.exception("notifier: header send failed", user_id=user_id)
            return

        for item in items:
            await self._send_one(user_id, item)

    async def _send_one(self, user_id: int, item: KufarItemDTO) -> None:
        n_photos = len(item.image_urls)
        caption = _format_item_caption(item)
        try:
            if n_photos >= 2:
                await self._send_album(user_id, item.image_urls, caption)
            elif n_photos == 1:
                await self._bot.send_photo(
                    user_id,
                    photo=item.image_urls[0],
                    caption=caption,
                )
            else:
                await self._bot.send_message(user_id, caption)
        except TelegramAPIError as e:
            logger.warning(
                "notifier: send failed, falling back to text",
                user_id=user_id,
                ad_id=item.ad_id,
                error=str(e),
            )
            await self._fallback_to_text(user_id, caption, item.ad_id)

    async def _send_album(
        self,
        user_id: int,
        image_urls: tuple[str, ...],
        caption: str,
    ) -> None:
        urls = image_urls[:_MEDIA_GROUP_MAX]
        media = [
            InputMediaPhoto(
                media=url,
                caption=caption if i == 0 else None,
                parse_mode="HTML" if i == 0 else None,
            )
            for i, url in enumerate(urls)
        ]
        await self._bot.send_media_group(chat_id=user_id, media=media)

    async def _fallback_to_text(
        self,
        user_id: int,
        caption: str,
        ad_id: int,
    ) -> None:
        try:
            await self._bot.send_message(user_id, caption)
        except TelegramAPIError:
            logger.exception(
                "notifier: text fallback failed",
                user_id=user_id,
                ad_id=ad_id,
            )
