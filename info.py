import re
import os
from os import environ
from time import time
from Script import script

# Regex pattern for checking integer IDs
id_pattern = re.compile(r'^[-+]?\d+$')

def is_enabled(value, default):
    if not value:
        return default
    if value.lower() in ["true", "yes", "1", "enable", "y"]:
        return True
    elif value.lower() in ["false", "no", "0", "disable", "n"]:
        return False
    return default

# --- Bot Credentials ---
BOT_USERNAME = environ.get("BOT_USERNAME", "Mikasa_Lovely_bot")
SESSION = environ.get('SESSION', 'Media_search')
required = ("API_ID", "API_HASH", "BOT_TOKEN", "DATABASE_URI", "ADMINS", "LOG_CHANNEL")
missing = [key for key in required if not environ.get(key, "").strip()]
if missing:
    raise RuntimeError("Missing environment variables: " + ", ".join(missing))
if not environ["API_ID"].strip().isdigit():
    raise RuntimeError("API_ID must be a number")
API_ID = int(environ["API_ID"])
API_HASH = environ.get('API_HASH', '')
BOT_TOKEN = environ.get('BOT_TOKEN', '')

# --- Modes & Settings ---
HYPER_MODE = is_enabled(environ.get('HYPER_MODE', 'False'), False)
REQUEST_FSUB_MODE = is_enabled(environ.get('REQUEST_FSUB_MODE', 'True'), True)
BOT_START_TIME = time()
USE_CAPTION_FILTER = is_enabled(environ.get('USE_CAPTION_FILTER', 'True'), True)

PICS = environ.get('PICS', 'https://i.ibb.co/p6SmhYv3/photo.jpg https://i.ibb.co/k6M0CyGs/photo.jpg https://i.ibb.co/JRDZjtwT/photo.jpg https://i.ibb.co/prB7zBV0/photo.jpg https://i.ibb.co/SDjyjk4M/photo.jpg https://i.ibb.co/mFbGL4yW/photo.jpg https://i.ibb.co/23TMfwyF/photo.jpg').split()

# --- Admins, Channels & Users ---
ADMINS = [int(admin) if id_pattern.search(admin) else admin for admin in environ.get('ADMINS', '').split()]
CHANNELS = [int(ch) if id_pattern.search(ch) else ch for ch in environ.get('CHANNELS', '').split()]
DEFAULT_AUTH_CHANNELS = [int(x) for x in environ.get("AUTH_CHANNEL", '').split() if x.lstrip('-').isdigit()]

# --- MongoDB Information ---
DATABASE_URI = environ.get('DATABASE_URI', "")
DATABASE_NAME = environ.get('DATABASE_NAME', "Cluster0")
COLLECTION_NAME = environ.get('COLLECTION_NAME', 'mn_files')

# --- File Channel Settings ---
FILE_CHANNELS = [int(ch) for ch in environ.get('FILE_CHANNELS', '-1001999941677').split()]
FILE_CHANNEL_SENDING_MODE = is_enabled(environ.get('FILE_CHANNEL_SENDING_MODE', 'False'), False)
FILE_AUTO_DELETE_SECONDS = int(environ.get('FILE_AUTO_DELETE_SECONDS', 3600))

# --- Logs & Support ---
LOG_CHANNEL = int(environ['LOG_CHANNEL'])
SUPPORT_CHAT = environ.get('SUPPORT_CHAT', 'https://t.me/Tamilmovieslink_bot')
VERIFY_LOG_CHANNEL = int(environ.get('VERIFY_LOG_CHANNEL') or LOG_CHANNEL)

# --- UI & Custom Features ---
P_TTI_SHOW_OFF = is_enabled(environ.get('P_TTI_SHOW_OFF', 'False'), False)
IMDB = is_enabled(environ.get('IMDB', 'False'), False)
SINGLE_BUTTON = is_enabled(environ.get('SINGLE_BUTTON', 'True'), True)
CUSTOM_FILE_CAPTION = environ.get("CUSTOM_FILE_CAPTION", f"{script.CUSTOM_FILE_CAPTION}")
IMDB_TEMPLATE = environ.get("IMDB_TEMPLATE", " : <a href={url}>{title}</a> \n : {year} \n : {rating}/ 10 \n : {genres}")
LONG_IMDB_DESCRIPTION = is_enabled(environ.get("LONG_IMDB_DESCRIPTION", "False"), False)
SPELL_CHECK_REPLY = is_enabled(environ.get("SPELL_CHECK_REPLY", "True"), True)
MAX_LIST_ELM = environ.get("MAX_LIST_ELM", None)
MELCOW_NEW_USERS = is_enabled(environ.get('MELCOW_NEW_USERS', "True"), True)
PROTECT_CONTENT = is_enabled(environ.get('PROTECT_CONTENT', "False"), False)

# --- Shortlink Configurations ---
SHORTLINK_URL = environ.get("SHORTLINK_URL", "arolinks.com")
SHORTLINK_API = environ.get("SHORTLINK_API", "")
IS_VERIFY = is_enabled(environ.get("IS_VERIFY", "True"), True)
VERIFY_EXPIRE = int(environ.get("VERIFY_EXPIRE", "600"))

# --- Search UI Stickers ---
WAIT_STICKERS = [
    "CAACAgUAAxkBAAFHdmhp4u2qHd7nMQnPWsgKNGc5nv6uogACPR0AArb0GFe5EjJNJRqswjsE",
    "CAACAgUAAxkBAAFU6ypqtg3ydjBSrMSwG8kbdLN0LWWftAACpjsAAtuwsVWtwglolGmPEz0E",
    "CAACAgUAAxkBAAFJMAtp_2W7Dwf7shW6QWUCE9KIB9PT2wAC7h4AArhHkFe1Sv3ZskzL0zsE",
    "CAACAgUAAxkBAAFJMA1p_2W-r3AXl0xk0pyRTlLUx0y-GwACdRwAAs3b-FcQ6RRr9fdJzTsE",
    "CAACAgUAAxkBAAFJMBdp_2XtMcruOoWoi8qfxOVEwtcQrgACfSIAAkHq-VfbPPjOrj0HxTsE",
    "CAACAgUAAxkBAAFU6w9qtguJQBCybAeBWhZAdvTVB9_TGQAC6yQAAgsVsVVkSseXw8OO8j0E",
    "CAACAgUAAxkBAAFJMBlp_2XvOZBoW8id9kXVYLfHliPJlwACGR4AAvc_AAFU6k2LTq0oK147BA"
]

# --- Channel Routing Setup ---
UPDATES_CHANNEL = int(environ.get("UPDATES_CHANNEL", "-1003803095451"))
MOVIE_DB_CHANNEL = int(environ.get("MOVIE_DB_CHANNEL", "-1001999941677"))
ANIME_CHANNEL_ID = int(environ.get("ANIME_CHANNEL_ID", "-1002591922002"))
USER_REQ_DB_CHANNEL = int(environ.get("USER_REQ_DB_CHANNEL", "-1003796989516"))
ALERT_LOG_CHANNEL_ID = int(environ.get("ALERT_LOG_CHANNEL_ID", "-1003602676231"))
MISSING_LOG_CHANNEL = int(environ.get("MISSING_LOG_CHANNEL", "-1003555146843"))
CAM_DB_CHANNEL = int(environ.get("CAM_DB_CHANNEL", "-1003952875911"))

# --- API Integrations ---
TMDB_API_KEY = environ.get("TMDB_API_KEY", "")

# Render supplies the public URL automatically for web services.
RENDER_URL = (environ.get("RENDER_URL") or environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
KEEP_ALIVE = is_enabled(environ.get("KEEP_ALIVE"), True)
