"""Shared helpers for the "single morphing message" UX pattern.

Each FSM stores ``anchor_chat_id`` + ``anchor_message_id`` in its state
the first time it sends a prompt; later steps then *edit* that same
message instead of spawning new ones. Callback-triggered steps can
either use ``callback.message.edit_text(...)`` directly (and re-store
the anchor) or go through :func:`edit_or_send` which handles the
fallback when the anchor is gone.
"""

from __future__ import annotations

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, Message


async def store_anchor(state: FSMContext, message: Message) -> None:
    """Mark ``message`` as the FSM's anchor — subsequent steps will edit it."""
    await state.update_data(
        anchor_chat_id=message.chat.id,
        anchor_message_id=message.message_id,
    )


async def edit_anchor(
    state: FSMContext,
    bot: Bot,
    *,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    """Try to edit the stored anchor. Returns ``True`` if it worked."""
    data = await state.get_data()
    chat_id = data.get("anchor_chat_id")
    mid = data.get("anchor_message_id")
    if chat_id is None or mid is None:
        return False
    try:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=mid,
            text=text,
            reply_markup=reply_markup,
        )
        return True
    except TelegramBadRequest:
        return False


async def edit_or_send(
    *,
    state: FSMContext,
    bot: Bot,
    fallback: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Edit the anchor if we have one, otherwise send a new message and
    re-anchor on it.
    """
    if await edit_anchor(state, bot, text=text, reply_markup=reply_markup):
        return
    sent = await fallback.answer(text, reply_markup=reply_markup)
    await store_anchor(state, sent)
