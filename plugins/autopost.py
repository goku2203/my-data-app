import logging
import asyncio
import re
import aiohttp
import html
from telegram_media import PHOTO_ERRORS
from scheduled_deletes import schedule
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from database.ia_filterdb import unpack_new_file_id
from utils import temp
from pyrogram.enums import ParseMode, ChatType, ChatMemberStatus
from pymongo.errors import PyMongoError

from info import UPDATES_CHANNEL, USER_REQ_DB_CHANNEL, ANIME_CHANNEL_ID, TMDB_API_KEY, ADMINS
from database.users_chats_db import db

logger = logging.getLogger(__name__)

# --- BATCH STORAGE ---
BATCH_DATA = {}
BATCH_TASKS = {}
CHANNEL_CONFIRMATION_TTL = 15
BATCH_DELAY = 10
POST_LIMIT = asyncio.Semaphore(2)

CHANNEL_LOCK = asyncio.Lock()


async def post_channels(client):
    config = await db.config.find_one({"_id": f"post_channels:{client.me.id}"}) or {}
    return {"tamil": config.get("tamil", UPDATES_CHANNEL), "hollywood": config.get("hollywood")}


def channel_summary(routes):
    return (
        f"Tamil: {routes['tamil'] or 'Not set'}\n"
        f"Hollywood: {routes['hollywood'] or 'Not set'}\n\n"
        "/settamil -100xxxxxxxxxx\n/sethollywood -100xxxxxxxxxx\n"
        "Use off instead of an ID to pause a channel."
    )


@Client.on_message(filters.private & filters.user(ADMINS) &
                   filters.command(["settamil", "sethollywood", "postchannels"]))
async def configure_channels(client, message):
    command, *args = message.command
    command = command.lower()
    try:
        if command == "postchannels":
            return await message.reply(channel_summary(await post_channels(client)))
        route = {"settamil": "tamil", "sethollywood": "hollywood"}[command]
        if len(args) != 1 or not re.fullmatch(r"-100[0-9]{1,13}|off", args[0].lower()):
            return await message.reply(f"Use /{command} -100xxxxxxxxxx or /{command} off")
        target = None
        if args[0].lower() != "off":
            target = int(args[0])
            try:
                chat = await client.get_chat(target)
                if chat.type != ChatType.CHANNEL or chat.id != target:
                    return await message.reply("Enter a Telegram channel ID, not a group ID.")
                member = await client.get_chat_member(target, "me")
                if member.status != ChatMemberStatus.OWNER and not (
                    member.status == ChatMemberStatus.ADMINISTRATOR
                    and getattr(member.privileges, "can_post_messages", False)
                ):
                    return await message.reply("Give the bot Post Messages permission first.")
            except Exception as exc:
                logger.warning("Destination check failed (%s)", type(exc).__name__)
                return await message.reply("Check the channel ID and add the bot as an admin with Post Messages permission.")
        async with CHANNEL_LOCK:
            routes = await post_channels(client)
            if target and target == routes["hollywood" if route == "tamil" else "tamil"]:
                return await message.reply("Choose different Tamil and Hollywood channels.")
            await db.config.update_one(
                {"_id": f"post_channels:{client.me.id}"}, {"$set": {route: target}}, upsert=True
            )
            routes[route] = target
        confirmation = await message.reply("Saved.\n" + channel_summary(routes))
        if target is not None:
            # Delete only the successful private ID command and its confirmation.
            await asyncio.gather(
                schedule(client, message, CHANNEL_CONFIRMATION_TTL),
                schedule(client, confirmation, CHANNEL_CONFIRMATION_TTL),
            )
    except PyMongoError:
        logger.exception("Could not access autopost settings")
        await message.reply("Database unavailable. Check /postchannels before retrying.")


@Client.on_message(filters.command("autopost") & filters.user(ADMINS))
async def toggle_autopost(client, message):
    current_status = await db.get_autopost()
    state = "ON ✅" if current_status else "OFF ❌"
    button_text = "Turn OFF 🔴" if current_status else "Turn ON 🟢"
    callback_data = "autopost_off" if current_status else "autopost_on"
    
    reply_markup = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(button_text, callback_data=callback_data)],
            [InlineKeyboardButton("Close ✖️", callback_data="close_data")]
        ]
    )
    
    await message.reply(
        f"**Autopost Status:** `{state}`\n\nManage destinations in private chat with /postchannels.",
        reply_markup=reply_markup,
        quote=True
    )

@Client.on_callback_query(filters.regex(r"^autopost_(on|off)$") & filters.user(ADMINS))
async def autopost_callback(client, query: CallbackQuery):
    action = query.data.split("_")[1]
    
    if action == "on":
        await db.set_autopost(True)
        new_status = True
        msg_text = "✅ **Autopost has been ENABLED!**\nUse /postchannels in private chat to check destinations."
    else:
        await db.set_autopost(False)
        new_status = False
        msg_text = "❌ **Autopost has been DISABLED!**\nBoth destinations are paused.\n*(Files will still be saved to the database normally)*"
    
    state = "ON ✅" if new_status else "OFF ❌"
    button_text = "Turn OFF 🔴" if new_status else "Turn ON 🟢"
    callback_data = "autopost_off" if new_status else "autopost_on"
    
    reply_markup = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(button_text, callback_data=callback_data)],
            [InlineKeyboardButton("✖️ Close", callback_data="close_data")]
        ]
    )
    
    await query.message.edit_text(
        f"{msg_text}\n\n**Current Status:** `{state}`",
        reply_markup=reply_markup
    )
    await query.answer(f"Autopost turned {action.upper()}", show_alert=False)

# --- 1. SMART INFO EXTRACTORS ---
AUDIO_TAGS = {
    "Tamil": r"tam|tamil|தமிழ்",
    "Telugu": r"tel|telugu|తెలుగు",
    "Hindi": r"hin|hindi|हिंदी|हिन्दी",
    "Malayalam": r"mal|malayalam|മലയാളം",
    "Kannada": r"kan|kannada|ಕನ್ನಡ",
    "English": r"eng|english|ஆங்கிலம்",
}
LANGUAGE_TAG = "(?:" + "|".join(AUDIO_TAGS.values()) + ")"
SUBTITLE = r"(?:subs?|subtitles?|subbed|srt|cc)"


def get_audio(caption, filename=None):
    """Prefer explicit audio metadata. Ignore links, release handles and subtitle labels."""
    text = re.sub(r"(?i)https?://\S+|@[\w]+", " ", f"{caption or ''}\n{filename or ''}")
    text = text.lower().replace("_", " ").replace("\u200b", "")
    text = re.sub(rf"\b{SUBTITLE}[ \t]*[:=–-][ \t]*[^|\n]*", " ", text)
    text = re.sub(rf"(?<!\w){LANGUAGE_TAG}[-. \t(\[]*{SUBTITLE}\b", " ", text)
    text = re.sub(rf"\b{SUBTITLE}[ .(\t]+{LANGUAGE_TAG}(?!\w)", " ", text)
    fields = re.findall(r"\b(?:audio(?: +languages?)?|languages?) *[:=–-] *([^\n]+)", text)
    if fields:
        text = " ".join(fields)
    else:
        # Avoid classifying titles like "English Vinglish (2012) Tamil" as English audio.
        candidates = []
        for line in text.splitlines():
            parts = re.split(r"\b(?:19|20)\d{2}\b", line, maxsplit=1)
            if len(parts) == 2:
                # Keep pre-year release tags, e.g. "[Tam + Eng] Film (2025)".
                candidates.extend(re.findall(r"\[([^\]]+)\]", parts[0]))
            candidates.append(parts[-1])
        text = "\n".join(candidates)
    langs = [lang for lang, tags in AUDIO_TAGS.items()
             if re.search(rf"(?<!\w)(?:{tags})(?!\w)", text)]
    if langs:
        return " - ".join(langs)
    return "Multi Audio" if re.search(r"\b(?:dual|multi)\b", text) else "Original Audio"


def audio_route(audio):
    languages = set(audio.split(" - "))
    if "English" in languages:
        return "hollywood"
    if languages.intersection(AUDIO_TAGS):
        return "tamil"
    return None


def get_clean_size(size):
    size = float(size)
    if size >= 1024**3:
        return f"{size / 1024**3:.1f}GB".replace(".0", "")
    elif size >= 1024**2:
        mb = int(size / 1024**2)
        # Neenga ketta rounding logic
        if 250 <= mb <= 290:
            mb = 250
        elif 550 <= mb <= 590:
            mb = 550
        elif 720 <= mb <= 740:
            mb = 730
        elif mb > 100:
            # Matha periya MB size ellam nearest 10-kku round aagum (e.g., 412 -> 410)
            mb = int(round(mb / 10.0) * 10)
        return f"{mb}MB"
    elif size >= 1024:
        return f"{int(size / 1024)}KB"
    else:
        return f"{int(size)}B"

def get_print_quality(filename):
    if not filename: return "HD Print"
    clean = filename.lower()
    if any(x in clean for x in ["bluray", "blu-ray", "brrip", "bdrip"]):
        return "Blu-Ray"
    elif any(x in clean for x in ["web-dl", "webrip", "web", "true web-dl"]):
        return "WEB-DL"
    elif any(x in clean for x in ["hdrip", "hd-rip"]):
        return "HDRip"
    elif any(x in clean for x in ["predvd", "pre-dvd", "hqpredvd", "cam", "camrip", "hdcam"]):
        return "PreDVD (Theater Print)"
    elif any(x in clean for x in ["dvdscr", "dvd-scr"]):
        return "DVDScr"
    elif any(x in clean for x in ["1080p", "720p", "4k", "2160p"]):
        return "HD Print"
        
    return "Original Print"

def get_clean_name(name):
    if not name: return ""
    clean = name.lower()

    year_match = re.search(r'\b(19|20)\d{2}\b', clean)
    if year_match:
        clean = clean[:year_match.start()]

    clean = re.sub(r'\.(mkv|mp4|avi|flv|webm)$', '', clean)

    junk_list = [
        "@goku_stark", "goku stark", "trollmaa", "@skmain1", "skmain1",
        "backup - tamil movies", "gokustark", "@gokustark", "www.", ".com", "t.me", "telegram"
    ]
    for junk in junk_list:
        clean = clean.replace(junk, "")

    clean = re.sub(r'[\[\(\{].*?[\]\)\}]', '', clean)
    clean = re.sub(r'\b\d{3,4}mb\b', '', clean)
    clean = re.sub(r'\b\d+(\.\d+)?gb\b', '', clean)

    junk_words = [
        "2160p", "4k", "1080p", "720p", "480p", "360p", "hdrip", "hq", "hd",
        "bd", "bluray", "blu-ray", "br-rip", "brrip", "web-dl", "web", "dvdscr",
        "dvd", "cam", "hdcam", "proper", "true", "avc", "remastered", "uncut",
        "extended", "dual", "multi", "audio", "esubs", "esub", "x264", "x265",
        "hevc", "dd5.1", "dd+", "aac", "ac3", "predvd", "pre-dvd", "hqpredvd",
        "hq-predvd", "camrip", "print", "ddp2", "ddp", "v2", "v1", "amzn",
        "hotstar", "zee5", "netflix", "org", "subs"
    ]
    for word in junk_words:
        clean = re.sub(r'\b' + re.escape(word) + r'\b', '', clean)

    langs = ["tamil", "telugu", "hindi", "english", "tam", "tel", "hin", "eng",
             "malayalam", "kannada", "hqaud"]
    for lang in langs:
        clean = re.sub(r'\b' + re.escape(lang) + r'\b', '', clean)

    clean = re.sub(r'[\[\]\(\)\{\}\-_./@|:+]', ' ', clean)
    clean = re.sub(r'\s+', ' ', clean).strip()

    return clean.title()

def get_year(filename):
    if not filename: return "N/A"
    match = re.search(r'\b(19|20)\d{2}\b', filename)
    return match.group(0) if match else "N/A"

def get_safe_name(name):
    return "\u200B".join(list(name))

async def get_tmdb_image(movie_name, year):
    if not TMDB_API_KEY:
        return None
    base = "https://api.themoviedb.org/3"
    poster = None
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as session:
            params = {"api_key": TMDB_API_KEY, "query": movie_name}
            async with session.get(f"{base}/search/movie", params=params) as response:
                response.raise_for_status()
                matches = (await response.json()).get("results") or []
            if not matches:
                return None
            movie = next((m for m in matches if (m.get("release_date") or "")[:4] == year), matches[0])
            if movie.get("poster_path"):
                poster = f"https://image.tmdb.org/t/p/w500{movie['poster_path']}"
            async with session.get(f"{base}/movie/{movie['id']}/images",
                                   params={"api_key": TMDB_API_KEY}) as response:
                response.raise_for_status()
                backdrops = (await response.json()).get("backdrops") or []
            for language in ("ta", "en"):
                for image in backdrops:
                    if image.get("iso_639_1") == language and image.get("file_path"):
                        return f"https://image.tmdb.org/t/p/w780{image['file_path']}"
    except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError, AttributeError) as exc:
        # Exception strings can contain the API key.
        logger.warning("TMDB lookup failed (%s)", type(exc).__name__)
    return poster


async def publish_post(client, image_url, caption, channel=UPDATES_CHANNEL):
    if image_url:
        try:
            return await client.send_photo(chat_id=channel, photo=image_url,
                                           caption=caption, parse_mode=ParseMode.HTML)
        except PHOTO_ERRORS as exc:
            logger.warning("Poster rejected (%s), sending links as text", type(exc).__name__)
    return await client.send_message(chat_id=channel, text=caption,
                                     disable_web_page_preview=True, parse_mode=ParseMode.HTML)


async def send_batched_post(client, key):
    await asyncio.sleep(BATCH_DELAY)
    BATCH_TASKS.pop(key, None)
    files = BATCH_DATA.pop(key, [])
    if not files:
        return
    try:
        async with POST_LIMIT:
            if not await db.get_autopost():
                return
            # Resolve the latest channel just before posting, including after a replacement.
            route = key[2]
            channel = (await post_channels(client))[route]
            if not channel:
                logger.warning("Autopost skipped: %s destination not configured or paused", route)
                return
            # Distinct files can have the same rounded size.
            unique = {f['link']: f for f in files}
            ordered = sorted(unique.values(), key=lambda f: f['raw_size'])
            for start in range(0, len(ordered), 24):
                await post_group(client, ordered[start:start + 24], channel)
    except Exception:
        logger.exception("Autopost failed")


async def post_group(client, files, channel):
    first = files[0]
    languages = {lang for f in files for lang in f['audio'].split(' - ') if lang != 'Original Audio'}
    priority = ['Tamil', 'Telugu', 'Hindi', 'Malayalam', 'Kannada', 'English', 'Multi Audio']
    audio = ' - '.join(lang for lang in priority if lang in languages) or 'Original Audio'
    quality = ' | '.join(sorted({f['print_q'] for f in files}))
    title = html.escape(get_safe_name(first['name'][:100]))
    year = first['year']
    caption = (
        f"🎬 <b>{title}</b>\n\n"
        f"<blockquote>🗓 <b><i>{get_safe_name('Year: ' + year)}</i></b>\n"
        f"🔊 <b><i>{get_safe_name('Audio: ' + audio)}</i></b>\n"
        f"💿 <b><i>{get_safe_name('Quality: ' + quality)}</i></b></blockquote>\n\n"
        f"📥 <b>{get_safe_name('Get Here:-')}</b>\n"
    )
    for index, file in enumerate(files):
        marker = "└" if index == len(files) - 1 else "├"
        caption += f"{marker} ⦿ <a href='{file['link']}'><b>{file['size']}</b></a>\n"

    caption += "━━━━━━━━━━━━━━━━━━\n"
    caption += "<blockquote><i>(Click the file size to download)</i></blockquote>\n\n"
    caption += "<b><a href='https://t.me/anime_love8'>ᐅ Super Channel ᐊ</a></b>\n\n"
    caption += "<b><a href='https://t.me/+0TPEBg7YCZM3NDM1'>💘 Anime Single File</a></b>"
    image = await get_tmdb_image(first['name'], year)
    await publish_post(client, image, caption, channel)


async def queue_post(client, message, media):
    raw_name = message.caption or media.file_name or "Unknown File"
    if message.chat.id in [ANIME_CHANNEL_ID, USER_REQ_DB_CHANNEL]:
        return
    audio = get_audio(message.caption, media.file_name)
    route = audio_route(audio)
    if not route:
        logger.info("Autopost skipped: no recognizable audio language")
        return
    if not await db.get_autopost():
        return
    file_id, _ = unpack_new_file_id(media.file_id)
    clean_name = get_clean_name(raw_name) or raw_name
    year = get_year(raw_name)
    key = (clean_name, year, route)
    file_data = {
        'name': clean_name,
        'year': year,
        'audio': audio,
        'print_q': get_print_quality(raw_name),
        'size': get_clean_size(media.file_size),
        'raw_size': media.file_size,
        'link': f"https://t.me/{temp.U_NAME}?start=file_{file_id}"
    }
    BATCH_DATA.setdefault(key, []).append(file_data)
    if key in BATCH_TASKS:
        if len(BATCH_DATA[key]) >= 24:
            return
        BATCH_TASKS[key].cancel()
    BATCH_TASKS[key] = asyncio.create_task(send_batched_post(client, key))
