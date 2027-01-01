import logging
import re
import asyncio
from pyrogram import Client, filters
from pyrogram.types import InputMediaPhoto
from pyrogram.enums import ParseMode
from info import ADMINS
from plugins.autopost import POST_CAPTIONS, LAST_POST, post_channels

logger = logging.getLogger(__name__)

# Auto Delete Helper Function (Ippo moonu message-um delete aagum)
async def auto_delete_helper(bot_msg, user_msg, delay=15, replied_photo=None):
    await asyncio.sleep(delay)
    for msg in [bot_msg, user_msg, replied_photo]:
        if msg:
            try:
                await msg.delete()
            except:
                pass

async def _post_target(client, argument):
    """Message IDs are only unique within one Telegram channel."""
    routes = await post_channels(client)
    channels = {ch for ch in routes.values() if ch}
    if not argument:
        channel, post_id = LAST_POST.get("channel"), LAST_POST.get("id")
    elif argument.isdecimal() and len(channels) == 1:
        channel, post_id = next(iter(channels)), int(argument)
    else:
        match = re.fullmatch(
            r"(?:https?://)?t\.me/(?:c/(\d+)|([A-Za-z0-9_]+))/(\d+)/?(?:\?.*)?",
            argument,
        )
        if not match:
            return None
        private_id, username, number = match.groups()
        channel = int("-100" + private_id) if private_id else (await client.get_chat("@" + username)).id
        post_id = int(number)
    if channel in channels and post_id:
        return channel, post_id
    return None


@Client.on_message(
    filters.private & filters.user(ADMINS) &
    filters.command(["setphoto", "set"])
)
async def set_post_photo(client, message):
    replied_photo = None
    try:
        # Check if it's a photo with caption OR a text message replying to a photo
        text = message.caption if message.photo else message.text
        parts = text.split()

        # Photo enga irukku nu kandupudikkanum
        if message.photo:
            file_id = message.photo.file_id
        elif message.reply_to_message and message.reply_to_message.photo:
            file_id = message.reply_to_message.photo.file_id
            replied_photo = message.reply_to_message # Photo-va eduthu vachikurom
        else:
            msg = await message.reply("⚠️ Photo not found. Please attach a photo and add the command in the caption, or reply to a photo with the command.")
            asyncio.create_task(auto_delete_helper(msg, message, 15))
            return
        
        target = await _post_target(client, parts[1] if len(parts) > 1 else None)
        if not target:
            msg = await message.reply("⚠️ Use /setphoto with a full post link from a configured channel.")
            asyncio.create_task(auto_delete_helper(msg, message, 15, replied_photo))
            return

        channel, post_id = target
        caption = POST_CAPTIONS.get((channel, post_id))
        if not caption:
            old = await client.get_messages(channel, post_id)
            if not old or not (old.caption or old.text):
                msg = await message.reply("⚠️ Post not found.")
                asyncio.create_task(auto_delete_helper(msg, message, 15, replied_photo))
                return
            caption = (old.caption or old.text).html
        
        await client.edit_message_media(
            chat_id=channel,
            message_id=post_id,
            media=InputMediaPhoto(
                file_id,
                caption=caption,
                parse_mode=ParseMode.HTML,
            ),
        )
        msg = await message.reply("✅ Photo updated successfully!")
        asyncio.create_task(auto_delete_helper(msg, message, 15, replied_photo)) # Moonaiyum delete panna anupurom
        
    except Exception as e:
        logger.error(f"setphoto error: {e}", exc_info=True)
        msg = await message.reply(f"⚠️ Error: {e}")
        asyncio.create_task(auto_delete_helper(msg, message, 15, replied_photo))
