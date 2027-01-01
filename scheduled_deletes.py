"""Persist file auto-deletes across process replacements on Render."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from pyrogram.errors import FloodWait, MessageIdInvalid
from pymongo.errors import PyMongoError
from database.connection import database

jobs = database.file_deletions
wake = asyncio.Event()
logger = logging.getLogger(__name__)


async def schedule(client, message, seconds):
    now = datetime.now(timezone.utc)
    chat, mid = message.chat.id, message.id
    job = {
        "_id": f"{client.me.id}:{chat}:{mid}",
        "bot": client.me.id,
        "chat": chat,
        "message": mid,
        "due": now + timedelta(seconds=seconds),
        "expires": now + timedelta(seconds=seconds, days=2),
    }
    try:
        await jobs.insert_one(job)
        wake.set()
    except PyMongoError:
        logger.warning("Unable to persist deletion. Using a local timer.")
        client.background_task(_local_delete(message, seconds))


async def _local_delete(message, seconds):
    await asyncio.sleep(seconds)
    try:
        await message.delete()
    except Exception as exc:
        logger.warning("Local deletion failed (%s)", type(exc).__name__)


async def process_next(client):
    job = await jobs.find_one({"bot": client.me.id}, sort=[("due", 1)])
    if not job:
        return 600
    # PyMongo returns naive UTC datetimes by default.
    delay = (job["due"].replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)).total_seconds()
    if delay > 0:
        return min(delay, 600)
    try:
        await client.delete_messages(job["chat"], job["message"])
    except MessageIdInvalid:
        pass
    except Exception as exc:
        wait = exc.value + 1 if isinstance(exc, FloodWait) else 300
        logger.warning("File deletion deferred (%s)", type(exc).__name__)
        await jobs.update_one(
            {"_id": job["_id"]}, {"$set": {"due": datetime.now(timezone.utc) + timedelta(seconds=wait)}}
        )
        return wait if isinstance(exc, FloodWait) else 0
    await jobs.delete_one({"_id": job["_id"]})
    return 0


async def run(client):
    while True:
        wake.clear()
        try:
            delay = await process_next(client)
            if delay:
                await asyncio.wait_for(wake.wait(), delay)
        except TimeoutError:
            continue
        except PyMongoError as exc:
            logger.warning("Deletion queue unavailable (%s)", type(exc).__name__)
            await asyncio.sleep(30)
