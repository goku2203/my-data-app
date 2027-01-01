from verification import issue_link, redeem
from telegram_media import PHOTO_ERRORS
from scheduled_deletes import schedule
from pyrogram.errors import MediaCaptionTooLong, EntityBoundsInvalid, EntitiesTooLong
import logging
import random
import asyncio
import re
import base64
import html
from datetime import datetime, timedelta


from pyrogram import Client, filters, enums
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from Script import script
from database.ia_filterdb import media_collection, get_file_details, unpack_new_file_id
from database.users_chats_db import db
from info import ADMINS, LOG_CHANNEL, VERIFY_LOG_CHANNEL, PICS, CUSTOM_FILE_CAPTION, FILE_CHANNELS, FILE_CHANNEL_SENDING_MODE, FILE_AUTO_DELETE_SECONDS, IS_VERIFY, VERIFY_EXPIRE
from utils import get_settings, get_size, save_group_settings, temp, check_verification, verify_user, parse_pre, build_settings_markup
from plugins.menu import START_BUTTONS
from plugins.fsub_manager import fsub_gate

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

AUTO_DELETE_SECONDS = 15
async def create_file_buttons(client, sent_message):
    buttons = []
    if sent_message.chat.username:
        message_link = f"https://t.me/{sent_message.chat.username}/{sent_message.id}"
    else:
        channel_id = str(sent_message.chat.id).replace('-100', '')
        message_link = f"https://t.me/c/{channel_id}/{sent_message.id}"
    
    try:
        chat = await client.get_chat(sent_message.chat.id)
        if chat.username:
            invite_link = f"https://t.me/{chat.username}"
        else:
            invite_link = (await client.create_chat_invite_link(
                sent_message.chat.id,
                name=f"FileAccess-{datetime.now().timestamp()}",
                expire_date=datetime.now() + timedelta(minutes=10),
                member_limit=1
            )).invite_link
        
        buttons.append([InlineKeyboardButton("📢 Jᴏɪɴ Cʜᴀɴɴᴇʟ", url=invite_link)])
        buttons.append([InlineKeyboardButton("🔗 View File", url=message_link)])
    except Exception as e:
        logger.error(f"Error creating invite: {e}")
        buttons.append([InlineKeyboardButton("🔗 View File", url=message_link)])
    
    return InlineKeyboardMarkup(buttons)

async def auto_delete_message(client, message, delay):
    try:
        await asyncio.sleep(delay)
        await message.delete()
    except Exception as e:
        logger.error(f"Error deleting message: {e}")

async def send_file_to_user(client, user_id, file_id, protect_content_flag, file_name=None, file_size=None, file_caption=None):
    name = html.escape(str(file_name or "Unknown File"))
    size = html.escape(str(file_size or "Unknown Size"))
    settings = await db.get_autodelete_settings()
    via_channel = FILE_CHANNEL_SENDING_MODE and bool(FILE_CHANNELS)
    delay = FILE_AUTO_DELETE_SECONDS if via_channel else settings['time'] * 60 if settings['enabled'] else None
    destination = random.choice(FILE_CHANNELS) if via_channel else user_id
    fallback = f"File: {file_name or 'Unknown File'}\nSize: {file_size or 'Unknown Size'}"
    caption = f"<b>📂 File:</b> <code>{name}</code>\n<b>💾 Size:</b> <code>{size}</code>"
    if CUSTOM_FILE_CAPTION:
        try:
            caption = CUSTOM_FILE_CAPTION.format(file_name=name, file_size=size, file_caption=file_caption or name)
            if delay:
                caption = caption.replace("10 Minute", f"{delay / 60:g} Minute")
            elif CUSTOM_FILE_CAPTION == script.CUSTOM_FILE_CAPTION:
                caption = caption.partition("━━━━━━━━━━━━━━━━━━")[0].rstrip()
        except (KeyError, ValueError, IndexError):
            logger.warning("Invalid CUSTOM_FILE_CAPTION template")

    options = dict(chat_id=destination, file_id=file_id, protect_content=protect_content_flag)
    try:
        try:
            sent = await client.send_cached_media(**options, caption=caption, parse_mode=enums.ParseMode.HTML)
        except (MediaCaptionTooLong, EntityBoundsInvalid, EntitiesTooLong, ValueError):
            sent = await client.send_cached_media(**options, caption=fallback[:500], parse_mode=enums.ParseMode.DISABLED)
        if delay is not None:
            await schedule(client, sent, delay)
        if via_channel:
            reply_markup = await create_file_buttons(client, sent)
            notice = await client.send_message(
                chat_id=user_id, text="**Your file is ready!**\n\nJoin the channel to view your file.",
                protect_content=True, reply_markup=reply_markup,
            )
            asyncio.create_task(auto_delete_message(client, notice, AUTO_DELETE_SECONDS))
    except Exception as exc:
        logger.warning("File delivery failed (%s)", type(exc).__name__)
        await client.send_message(user_id, "Unable to send this file. Please try again later.")


@Client.on_message(filters.command("start") & filters.incoming)
async def start(client, message):
    # 🎯 GROUP-LA START KUDUTHA VARA VENDIYA BUTTONS
    if message.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        buttons = [
            [
                InlineKeyboardButton("🎬 Aɴɪᴍᴇ Cʜᴀɴɴᴇʟ", url="https://t.me/Anime_single"),
                InlineKeyboardButton('📢 Mᴀɪɴ Cʜᴀɴɴᴇʟ', url='https://t.me/super_goku_god')
            ],
            [
                InlineKeyboardButton("👨‍💻 Cᴏɴᴛᴀᴄᴛ Aᴅᴍɪɴ", url="https://t.me/Tamilmovieslink_bot")
            ]
        ]
            
        reply_markup = InlineKeyboardMarkup(buttons)
        await message.reply(script.START_TXT.format(message.from_user.mention if message.from_user else message.chat.title, temp.U_NAME, temp.B_NAME), reply_markup=reply_markup)
        await asyncio.sleep(2)
        if not await db.get_chat(message.chat.id):
            total=await client.get_chat_members_count(message.chat.id)
            await client.send_message(LOG_CHANNEL, script.LOG_TEXT_G.format(message.chat.title, message.chat.id, total, "Unknown"))        
            await db.add_chat(message.chat.id, message.chat.title)
        return 

    if not message.from_user:
        return
    if not await db.is_user_exist(message.from_user.id):
        await db.add_user(message.from_user.id, message.from_user.first_name)
        try:
            await client.send_message(LOG_CHANNEL, script.LOG_TEXT_P.format(message.from_user.id, message.from_user.mention))
        except Exception as exc:
            logger.warning("New user log failed (%s)", type(exc).__name__)

    # 🔐 FSub: bot start / file link / autopost link - ellathukkum MUDHALLA fsub page.
    # Join pannina udane automatic-aa inthe same /start flow thirumba run aagum (verify page / file).
    if await fsub_gate(client, message, resume=lambda: start(client, message)):
        return

    # 🎯 BOT PM-LA START KUDUTHA VARA VENDIYA BUTTONS
    if len(message.command) != 2 or (len(message.command) == 2 and message.command[1] in ["subscribe", "error", "okay", "help", "start", "fsub"]):
        
        reply_markup = InlineKeyboardMarkup(START_BUTTONS)
        
        caption = script.START_TXT.format(message.from_user.mention, temp.U_NAME, temp.B_NAME)
        options = dict(reply_markup=reply_markup, parse_mode=enums.ParseMode.HTML, protect_content=True)
        if PICS:
            try:
                return await message.reply_photo(photo=random.choice(PICS), caption=caption, **options)
            except PHOTO_ERRORS:
                pass
        return await message.reply_text(caption, **options)

    if len(message.command) == 2 and message.command[1].startswith('mntgx-'):
        searches = message.command[1].split("-", 1)[1] 
        search = searches.replace('-', ' ')
        message.text = search 
        from plugins.pm_filter import auto_filter
        await auto_filter(client, message) 
        return

    data = message.command[1]
    is_just_verified = False
    
    if data.startswith("verify_"):
        data = await redeem(data.removeprefix("verify_"), message.from_user.id)
        if not data:
            return await message.reply_text("Verification expired or invalid. Please request the file again.")
        v_settings = await verify_user(message.from_user.id)
        is_just_verified = True
        if v_settings.get('mode') == 'time':
            success_msg = f"<b>✅ Vᴇʀɪғɪᴄᴀᴛɪᴏɴ Sᴜᴄᴄᴇssғᴜʟ!</b>\n\n<i>Your access is activated for {v_settings.get('hours', 0)} Hours. File Uploading... Please wait...</i>"
        else:
            success_msg = "<b>✅ Vᴇʀɪғɪᴄᴀᴛɪᴏɴ Sᴜᴄᴄᴇssғᴜʟ!</b>\n\n<i>File Uploading... Please wait...</i>"

        v_msg = await message.reply_text(success_msg, protect_content=True)
        asyncio.create_task(auto_delete_helper(v_msg, 5))

        try:
            user_mention = message.from_user.mention if message.from_user else "Unknown"
            user_id = message.from_user.id
            log_msg = script.VERIFY_LOG_TXT.format(
                mention=user_mention,
                id=user_id,
                mode=str(v_settings.get('mode', '')).title()
            )
            await client.send_message(chat_id=VERIFY_LOG_CHANNEL, text=log_msg)
        except Exception as e:
            logger.error(f"Verify Log Error: {e}")

    if IS_VERIFY and not is_just_verified:
        if not await check_verification(client, message.from_user.id):
            
            del_seconds = VERIFY_EXPIRE
            
            anim_msg = await message.reply_text("<b><i>⏳ Fetching File Details... Please wait!</i></b>", parse_mode=enums.ParseMode.HTML, protect_content=True)
            files_ = await get_file_details(data)
            if not files_:
                await anim_msg.edit_text(script.DELETED_FILE_TXT, parse_mode=enums.ParseMode.HTML)
                asyncio.create_task(auto_delete_helper(anim_msg, 30))
                return
            raw_caption = html.escape(files_[0].file_name[:300])
            verify_url = await issue_link(temp.U_NAME, message.from_user.id, data)
            if not verify_url:
                await anim_msg.edit_text("Verification is temporarily unavailable. Please contact the bot admin.")
                asyncio.create_task(auto_delete_helper(anim_msg, 60))
                return
            buttons = [
                [InlineKeyboardButton("✨ Click Here To Verify ✨", url=verify_url)],
                [InlineKeyboardButton("❓ How to Download ❓", url="https://t.me/howtoo1/7")]
            ]
            
            v_settings = await db.get_verify_settings()
            
            if v_settings['mode'] == 'time':
                verify_text = (
                    "<b>🎉 Premium Access : Activation Required!</b>\n\n"
                    f"<blockquote>🚀 <b>Activate {v_settings['hours']} Hours Unlimited Access!</b>\n\n"
                    f"<i>Verify just one time! Enjoy unlimited direct downloads for the next {v_settings['hours']} hours without any links.</i></blockquote>\n\n"
                    "⚠️ <b>Note : </b><i>Tap Verify, then Continue. Finish all steps in the same browser.</i>"
                )
            else:
                verify_text = (
                    "<b>🔒 File Locked : Verification Required!</b>\n\n"
                    f"<blockquote>📂 <b>File:</b> <i>{raw_caption}</i>\n\n"
                    "<i>Please verify to unlock this file. You will get direct file access after verification.</i></blockquote>\n\n"
                    "⚠️ <b>Note : </b><i>Tap Verify, then Continue. Finish all steps in the same browser.</i>"
                )
                
            await anim_msg.edit_text(
                text=verify_text,
                reply_markup=InlineKeyboardMarkup(buttons),
                parse_mode=enums.ParseMode.HTML
            )
            
            asyncio.create_task(auto_delete_helper(anim_msg, del_seconds))
            return

    files = await get_file_details(data)
    if not files:
        msg = await message.reply(script.DELETED_FILE_TXT, parse_mode=enums.ParseMode.HTML)
        asyncio.create_task(auto_delete_helper(msg, 30, message))
        return
    file = files[0]
    prefix = data.partition("_")[0]
    if not prefix.startswith("file"):
        try:
            decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("ascii")
            prefix = decoded.partition("_")[0]
        except (ValueError, UnicodeError):
            pass
    protect, _ = parse_pre(prefix)
    await send_file_to_user(
        client=client, user_id=message.from_user.id, file_id=file.file_id,
        protect_content_flag=protect, file_name=file.file_name,
        file_size=get_size(file.file_size), file_caption=file.caption,
    )


@Client.on_message(filters.command('logs') & filters.user(ADMINS))
async def log_file(bot, message):
    try:
        await message.reply_document('TelegramBot.txt')
    except Exception as e:
        await message.reply(str(e))

@Client.on_message(filters.command('delete') & filters.user(ADMINS))
async def delete(bot, message):
    reply = message.reply_to_message
    if reply and reply.media:
        msg = await message.reply("Processing...⏳", quote=True)
    else:
        await message.reply('Reply to file with /delete which you want to delete', quote=True)
        return

    for file_type in ("document", "video", "audio"):
        media = getattr(reply, file_type, None)
        if media is not None:
            break
    else:
        await msg.edit('This is not supported file format')
        return
    
    file_id, file_ref = unpack_new_file_id(media.file_id)

    result = await media_collection.delete_one({
        '_id': file_id,
    })
    if result.deleted_count:
        await msg.edit('File is successfully deleted from database')
    else:
        file_name = re.sub(r"(_|\-|\.|\+)", " ", str(media.file_name))
        result = await media_collection.delete_many({
            'file_name': file_name,
            'file_size': media.file_size,
            'mime_type': media.mime_type
            })
        if result.deleted_count:
            await msg.edit('File is successfully deleted from database')
        else:
            result = await media_collection.delete_many({
                'file_name': media.file_name,
                'file_size': media.file_size,
                'mime_type': media.mime_type
            })
            if result.deleted_count:
                await msg.edit('File is successfully deleted from database')
            else:
                await msg.edit('File not found in database')


@Client.on_message(filters.command('settings') & filters.user(ADMINS))
async def settings(client, message):
    userid = message.from_user.id if message.from_user else None
    if not userid:
        return await message.reply("You are an anonymous admin. Please use this command with your personal account.")
    chat_type = message.chat.type

    if chat_type == enums.ChatType.PRIVATE:
        grp_id = message.chat.id
        title = "Bot PM"
    elif chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        grp_id = message.chat.id
        title = message.chat.title
        st = await client.get_chat_member(grp_id, userid)
        if (
            st.status != enums.ChatMemberStatus.ADMINISTRATOR
            and st.status != enums.ChatMemberStatus.OWNER
            and userid not in ADMINS and str(userid) not in ADMINS
        ):
            return
    else:
        return

    settings = await get_settings(grp_id)

    if settings is not None:
        reply_markup = build_settings_markup(settings, grp_id, await db.get_autodelete_settings())

        await message.reply_text(
            text=f"<b>Change Your Settings for {title} As Your Wish ⚙</b>",
            reply_markup=reply_markup,
            disable_web_page_preview=True,
            parse_mode=enums.ParseMode.HTML,
            reply_to_message_id=message.id
        )

@Client.on_message(filters.command('set_template'))
async def save_template(client, message):
    userid = message.from_user.id if message.from_user else None
    if not userid:
        return await message.reply("You are an anonymous admin. Please use this command with your personal account.")
    chat_type = message.chat.type
    is_bot_admin = userid in ADMINS or str(userid) in ADMINS

    if chat_type == enums.ChatType.PRIVATE:
        if not is_bot_admin:
            return
        if len(message.command) < 2:
            return await message.reply(
                "<b>Usage:</b>\n"
                "• <code>/set_template &lt;template&gt;</code> (for Bot PM)\n"
                "• <code>/set_template -100xxxxxxxxxx &lt;template&gt;</code> (for a Group)",
                parse_mode=enums.ParseMode.HTML,
                quote=True,
            )
        first_arg = message.command[1]
        if re.fullmatch(r"-100\d+", first_arg) and len(message.command) >= 3:
            grp_id = int(first_arg)
            template = message.text.split(None, 2)[2]
            try:
                chat = await client.get_chat(grp_id)
                title = chat.title or str(grp_id)
            except Exception:
                title = str(grp_id)
        else:
            grp_id = message.chat.id
            title = "Bot PM"
            template = message.text.split(" ", 1)[1]
    elif chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        grp_id = message.chat.id
        title = message.chat.title
        st = await client.get_chat_member(grp_id, userid)
        if (
            st.status != enums.ChatMemberStatus.ADMINISTRATOR
            and st.status != enums.ChatMemberStatus.OWNER
            and not is_bot_admin
        ):
            return
        if len(message.command) < 2:
            return await message.reply("<b>Usage:</b> <code>/set_template &lt;template&gt;</code>", parse_mode=enums.ParseMode.HTML, quote=True)
        template = message.text.split(" ", 1)[1]
    else:
        return

    sts = await message.reply("⏳ Saving template...")
    await save_group_settings(grp_id, 'template', template)
    await sts.edit(f"✅ Successfully changed template for <b>{html.escape(str(title))}</b> to:\n\n<code>{html.escape(template)}</code>", parse_mode=enums.ParseMode.HTML)

@Client.on_message(filters.command("plan") & filters.private)
async def premium_plans(client, message):
    try:
        payment_link = "https://upi.pe/gokula8@ibl" 
        admin_link = "https://t.me/Screenshot_gk_bot" 
        plan_image = "https://i.ibb.co/YFFY84YX/photo.jpg"
        
        caption = (
            "<b>💎 PREMIUM PLANS & PRICING 💎</b>\n\n"
            "Do you want to use the bot <b>Without Ads</b> and in <b>High Speed</b>?\n"
            "Select one of the plans below! 👇\n\n"
            "<blockquote><b>🔥 CHEAPEST PRICES:</b>\n"
            "✨ <b>1 Day:</b> ₹9 Only\n"
            "✨ <b>7 Days:</b> ₹59 Only\n"
            "✨ <b>24 Months:</b> ₹99 Only (Best Offer! 🤩)</blockquote>\n\n"
            "<b>💡 How to Pay?</b>\n"
            "1. Click the <b>'Pay Now'</b> button below.\n"
            "2. Make the payment and take a <b>Screenshot</b>.\n"
            "3. Click <b>'Send Screenshot'</b> and send it to the Admin.\n\n"
            "<i>✅ Premium will be activated once the verification is done!</i>"
        )
        
        buttons = [
            [
                InlineKeyboardButton("💳 Pay Now / QR Code", url=payment_link),
                InlineKeyboardButton("🧾 Send Screenshot", url=admin_link)
            ],
            [
                InlineKeyboardButton("✖️ Close", callback_data="close_data")
            ]
        ]
        
        await message.reply_photo(
            photo=plan_image,
            caption=caption,
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML
        )
    except Exception as e:
        print(f"Plan Command Error: {e}")

async def auto_delete_helper(bot_msg, delay, user_msg=None):
    try:
        await asyncio.sleep(delay)
        await bot_msg.delete()
        if user_msg:
            await user_msg.delete()
    except:
        pass
