import logging
import random
from pyrogram import Client, filters, enums
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from Script import script
from info import PICS
from telegram_media import edit_menu
from utils import temp

logger = logging.getLogger(__name__)

# ==========================================
# 👇 START BUTTONS INGA THAAN IRUKKANUM 👇
# ==========================================
START_BUTTONS = [
    [
        InlineKeyboardButton("Hᴇʟᴘ", callback_data="help"),
        InlineKeyboardButton("Aʙᴏᴜᴛ", callback_data="about")
    ],
    [
        InlineKeyboardButton("Cᴏɴᴛᴀᴄᴛ Aᴅᴍɪɴ", url="https://t.me/Tamilmovieslink_bot"),
        InlineKeyboardButton("Pʀᴇᴍɪᴜᴍ Pʟᴀɴs", callback_data="premium_data")
    ],
    [
        InlineKeyboardButton("Aɴɪᴍᴇ Cʜᴀɴɴᴇʟ", url="https://t.me/Anime_single"), 
        InlineKeyboardButton("Mᴏᴠɪᴇ Uᴘᴅᴀᴛᴇs", url="https://t.me/super_goku_god")
        
    ]
]

@Client.on_callback_query(filters.regex("^(start|start_data|help|about)$"))
async def menu_callbacks_handler(client: Client, query: CallbackQuery):
    data = query.data
    
    if data == "start" or data == "start_data":
        
        # Mela irukkura START_BUTTONS ah direct ah call pandrom
        reply_markup = InlineKeyboardMarkup(START_BUTTONS)
        
        try:
            txt = script.START_TXT.format(query.from_user.mention, temp.U_NAME, temp.B_NAME)
        except:
            txt = script.START_TXT.format(query.from_user.mention)
            
        return await edit_menu(query, random.choice(PICS) if PICS else None, txt, reply_markup)

    elif data == "help":
        buttons = [
            [
                InlineKeyboardButton("🔍 Rᴇᴏ̨ᴜᴇsᴛ Mᴏᴠɪᴇ", url="https://t.me/Tamilmovieslink_bot")
            ],
            [
                InlineKeyboardButton("💎 Pʀᴇᴍɪᴜᴍ Pʟᴀɴs", callback_data="premium_data")
            ],
            [
                InlineKeyboardButton("⬅️ Bᴀᴄᴋ", callback_data="start_data"),
                InlineKeyboardButton("✖️ Cʟᴏsᴇ", callback_data="close_data")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(buttons)
        
        return await edit_menu(query, random.choice(PICS) if PICS else None, script.HELP_TXT.format(query.from_user.mention), reply_markup)

    elif data == "about":
        buttons = [[
            InlineKeyboardButton('⬅️ Bᴀᴄᴋ', callback_data='start'),
            InlineKeyboardButton('🧑‍💻 Cᴏɴᴛᴀᴄᴛ Aᴅᴍɪɴ', url='https://t.me/Tamilmovieslink_bot')
        ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        
        return await edit_menu(query, random.choice(PICS) if PICS else None, script.ABOUT_TXT.format(temp.B_NAME), reply_markup)
