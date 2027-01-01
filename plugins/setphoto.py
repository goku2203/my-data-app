import logging
import asyncio
from pyrogram import Client, filters
from pyrogram.types import InputMediaPhoto
from pyrogram.enums import ParseMode
from info import ADMINS, UPDATES_CHANNEL
from plugins.autopost import POST_CAPTIONS, LAST_POST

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

@Client.on_message(
    filters.private & filters.user(ADMINS) &
    filters.command(["setphoto", "set"])
)
async def set_post_photo(client, message):
    try:
        # Check if it's a photo with caption OR a text message replying to a photo
        text = message.caption if message.photo else message.text
        parts = text.split()
        
        replied_photo = None # Original photo-va store panna
        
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
        
        # Link kudutha antha post, illana kadaisi autopost
        if len(parts) > 1:
            post_id = int(parts[1].rstrip("/").split("/")[-1])
        else:
            post_id = LAST_POST.get("id")
        
        if not post_id:
            msg = await message.reply("⚠️ Post ID not found. Please provide the post link.")
            asyncio.create_task(auto_delete_helper(msg, message, 15, replied_photo))
            return
        
        # Original caption iruntha athai use pannum
        caption = POST_CAPTIONS.get(post_id)
        if not caption:
            old = await client.get_messages(UPDATES_CHANNEL, post_id)
            if not old or not (old.caption or old.text):
                msg = await message.reply("⚠️ Post not found.")
                asyncio.create_task(auto_delete_helper(msg, message, 15, replied_photo))
                return
            caption = (old.caption or old.text).html
        
        await client.edit_message_media(
            chat_id=UPDATES_CHANNEL,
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
