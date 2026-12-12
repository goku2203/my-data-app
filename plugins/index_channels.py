import asyncio
import html
import re
from pyrogram import Client, filters, enums
from pyrogram.enums import ChatMemberStatus
from info import ADMINS
from database.channel_db import add_index_channel, del_index_channel, get_all_index_channels


async def _auto_delete(bot_msg, user_msg, delay=30):
    await asyncio.sleep(delay)
    for m in (bot_msg, user_msg):
        try:
            if m:
                await m.delete()
        except Exception:
            pass


def _reply_later(bot_msg, user_msg, delay=30):
    asyncio.create_task(_auto_delete(bot_msg, user_msg, delay))


async def _resolve_channel(client, arg: str):
    arg = arg.strip()
    if re.fullmatch(r"-?\d+", arg):
        target = int(arg)
    else:
        m = re.search(r"(?:t\.me/|telegram\.me/)([A-Za-z0-9_]{4,})", arg)
        target = m.group(1) if m else arg.lstrip("@")
    return await client.get_chat(target)


@Client.on_message(filters.command("addindex") & filters.private & filters.user(ADMINS))
async def add_index_cmd(client, message):
    if len(message.command) < 2:
        k = await message.reply(
            "<b>Usage:</b> <code>/addindex -100xxxxxxxxxx</code> (or <code>@username</code>)",
            parse_mode=enums.ParseMode.HTML,
        )
        return _reply_later(k, message, 15)

    try:
        chat = await _resolve_channel(client, message.command[1])
    except Exception as e:
        k = await message.reply(
            f"❌ <b>Channel kidaikkala:</b> <code>{type(e).__name__}</code>\n"
            "Bot-a first antha channel-la admin aakkunga.",
            parse_mode=enums.ParseMode.HTML,
        )
        return _reply_later(k, message, 20)

    channel_id = chat.id
    existing = await get_all_index_channels()
    if channel_id in existing:
        k = await message.reply("ℹ️ Indha channel already Auto-Index list-la irukku.")
        return _reply_later(k, message, 15)

    try:
        me = await client.get_chat_member(channel_id, "me")
        if me.status != ChatMemberStatus.ADMINISTRATOR:
            raise ValueError("not admin")
    except Exception:
        k = await message.reply(
            "❌ <b>Bot antha channel-la admin illa.</b>\n"
            "Admin aakkitu thirumba <code>/addindex</code> try pannunga.",
            parse_mode=enums.ParseMode.HTML,
        )
        return _reply_later(k, message, 25)

    await add_index_channel(channel_id)
    total = len(existing) + 1
    k = await message.reply(
        f"✅ <b>Auto-Index Channel Added</b>\n\n"
        f"<b>Name:</b> {html.escape(chat.title or 'Channel')}\n"
        f"<b>ID:</b> <code>{channel_id}</code>\n"
        f"<b>Total:</b> <code>{total}</code>\n\n"
        "<i>Inime indha channel-la varra puthu files ellam automatic-aa index &amp; autopost aagum.</i>",
        parse_mode=enums.ParseMode.HTML,
    )
    _reply_later(k, message, 30)


@Client.on_message(filters.command("delindex") & filters.private & filters.user(ADMINS))
async def del_index_cmd(client, message):
    if len(message.command) < 2:
        k = await message.reply(
            "<b>Usage:</b> <code>/delindex -100xxxxxxxxxx</code>",
            parse_mode=enums.ParseMode.HTML,
        )
        return _reply_later(k, message, 15)

    arg = message.command[1].strip()
    channel_id = None
    if re.fullmatch(r"-?\d+", arg):
        channel_id = int(arg)
    else:
        try:
            channel_id = (await _resolve_channel(client, arg)).id
        except Exception:
            pass

    existing = await get_all_index_channels()
    if channel_id not in existing:
        k = await message.reply("ℹ️ Indha channel Auto-Index list-la illa.")
        return _reply_later(k, message, 15)

    await del_index_channel(channel_id)
    k = await message.reply(
        f"🗑️ <b>Auto-Index Channel Removed</b>\n"
        f"<b>ID:</b> <code>{channel_id}</code>\n"
        f"<b>Total:</b> <code>{len(existing) - 1}</code>",
        parse_mode=enums.ParseMode.HTML,
    )
    _reply_later(k, message, 30)


@Client.on_message(filters.command("listindex") & filters.private & filters.user(ADMINS))
async def list_index_cmd(client, message):
    channels = await get_all_index_channels()
    if not channels:
        k = await message.reply("ℹ️ Auto-Index channel onnum add pannala.\nUse <code>/addindex -100...</code>", parse_mode=enums.ParseMode.HTML)
        return _reply_later(k, message, 15)

    text = f"<b>📡 Auto-Index Channels</b>  <code>({len(channels)})</code>\n\n"
    for ch in channels:
        try:
            chat = await client.get_chat(ch)
            me = await client.get_chat_member(ch, "me")
            ok = me.status == ChatMemberStatus.ADMINISTRATOR
            name = html.escape(chat.title or "Channel")
            state = "✅ Bot Admin" if ok else "⚠️ Bot admin illa"
        except Exception:
            name, state = "Unknown Channel", "❌ Bot access illa"
        text += f"➜ <b>{name}</b>\n   <code>{ch}</code> • {state}\n"

    k = await message.reply(text, parse_mode=enums.ParseMode.HTML)
    _reply_later(k, message, 60)
