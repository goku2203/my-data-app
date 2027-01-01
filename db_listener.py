"""Save each incoming file once, after any channel auto-caption edit."""
import asyncio
import logging

from pyrogram import Client, filters
from database.channel_db import is_index_channel
from database.ia_filterdb import save_file
from info import CHANNELS, MOVIE_DB_CHANNEL, USER_REQ_DB_CHANNEL, CAM_DB_CHANNEL
from plugins import autopost

logger = logging.getLogger(__name__)
refresh_limit = asyncio.Semaphore(2)
media_filter = filters.document | filters.video | filters.audio


async def index_message(bot, message, refresh):
    try:
        dynamic = await is_index_channel(message.chat.id)
        if not dynamic and not refresh:
            return
        if refresh:
            # Other caption bots may take a few seconds to finish.
            await asyncio.sleep(8)
            try:
                async with refresh_limit:
                    message = await bot.get_messages(message.chat.id, message.id)
            except Exception as exc:
                logger.warning("Caption refresh failed (%s)", type(exc).__name__)
        if not message or not message.media or message.media.value not in ("document", "video", "audio"):
            return
        media = getattr(message, message.media.value)
        media.file_type = message.media.value
        media.caption = message.caption
        _, result = await save_file(media)
        if dynamic and result != 2:
            await autopost.queue_post(bot, message, media)
    except Exception:
        logger.exception("Unable to index incoming media")


@Client.on_message((filters.channel | filters.group) & media_filter, group=1)
async def media(bot, message):
    source = message.chat.id
    username = (message.chat.username or "").lower()
    configured = source in CHANNELS or any(
        isinstance(ch, str) and ch.lstrip("@").lower() == username for ch in CHANNELS
    )
    refresh = configured and source in (MOVIE_DB_CHANNEL, USER_REQ_DB_CHANNEL, CAM_DB_CHANNEL)
    if refresh:
        bot.background_task(index_message(bot, message, True))
    else:
        await index_message(bot, message, False)
