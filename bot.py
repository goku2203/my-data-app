import uvloop
import logging
import logging.config
import os
import asyncio
from datetime import datetime, timezone
import aiohttp
from aiohttp import web as webserver

# Get logging configurations
logging.config.fileConfig("logging.conf")
logging.getLogger().setLevel(logging.INFO)
logging.getLogger("pyrogram").setLevel(logging.ERROR)
logging.getLogger("imdbpy").setLevel(logging.ERROR)
logging.getLogger("asyncio").setLevel(logging.WARNING)

# Pyrofork captures the current loop during import.
loop = uvloop.new_event_loop()
asyncio.set_event_loop(loop)

from pyrogram import Client, __version__, enums, idle
from pyrogram.errors import FloodWait
from database.connection import client as mongo_client
import verification
import scheduled_deletes
from database.users_chats_db import db
from info import (
    SESSION,
    API_ID,
    API_HASH,
    BOT_TOKEN,
    KEEP_ALIVE,
    LOG_CHANNEL,
    DEFAULT_AUTH_CHANNELS,
    RENDER_URL,
    ADMINS,
)
from utils import temp
from typing import Union, AsyncGenerator
from pyrogram import types
from os import environ

# Peer ID invalid fix
from pyrogram import utils as pyroutils

pyroutils.MIN_CHAT_ID = -999999999999
pyroutils.MIN_CHANNEL_ID = -100999999999999

PORT = environ.get("PORT", "10000")
READY = webserver.AppKey("ready", asyncio.Event)

routes = webserver.RouteTableDef()


@routes.get("/", allow_head=True)
async def root_route_handler(request):
    return await health_route_handler(request)


@routes.get("/health", allow_head=True)
async def health_route_handler(request):
    if not request.app[READY].is_set():
        return webserver.Response(text="Starting or stopping", status=503)
    return webserver.Response(text="OK")


_VERIFY_HTML = None
_BROWSER_COOKIE = "__Host-mikasa-visit"
_PRIVATE = {
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
}


def verification_page(view, status=200):
    global _VERIFY_HTML
    if _VERIFY_HTML is None:
        with open(os.path.join(os.path.dirname(__file__), "verify.html"), encoding="utf-8") as f:
            _VERIFY_HTML = f.read()
    # Only fixed internal view names are inserted, never URLs, tokens, or request data.
    return webserver.Response(
        status=status,
        content_type="text/html",
        headers=_PRIVATE,
        text=_VERIFY_HTML.replace("__VERIFY_VIEW__", view),
    )


def visit_response(view, destination):
    if view == "redirect":
        raise webserver.HTTPSeeOther(location=destination, headers=_PRIVATE)
    status = {"unavailable": 503, "expired": 410, "mismatch": 403, "early": 429}[view]
    return verification_page(view, status)


@routes.get("/verify", allow_head=True)
async def verify_route_handler(request):
    code = request.query.get("code", "")
    if not verification.CODE.fullmatch(code):
        return verification_page("expired", 400)
    if not await verification.available(code):
        return verification_page("expired", 410)
    response = verification_page("check")
    browser = request.cookies.get(_BROWSER_COOKIE, "")
    if not verification.CODE.fullmatch(browser):
        browser = verification.new_code()
    response.set_cookie(
        _BROWSER_COOKIE,
        browser,
        secure=True,
        httponly=True,
        samesite="Lax",
        path="/",
        max_age=verification.VERIFY_EXPIRE,
    )
    return response


@routes.post("/verify/continue")
async def continue_handler(request):
    if request.headers.get("Sec-Fetch-Site") not in (None, "same-origin"):
        return verification_page("mismatch", 403)
    browser = request.cookies.get(_BROWSER_COOKIE, "")
    if not verification.CODE.fullmatch(browser):
        return verification_page("cookies", 403)
    if request.content_type != "application/x-www-form-urlencoded":
        return verification_page("expired", 400)
    page = (await request.post()).get("code", "")
    if not verification.CODE.fullmatch(page):
        return verification_page("expired", 400)
    return visit_response(*await verification.begin_visit(page, browser))


@routes.get("/verify/return", allow_head=False)
async def return_handler(request):
    ticket = request.query.get("ticket", "")
    browser = request.cookies.get(_BROWSER_COOKIE, "")
    if not verification.CODE.fullmatch(ticket) or not verification.CODE.fullmatch(browser):
        return verification_page("mismatch", 403)
    return visit_response(*await verification.finish_visit(ticket, browser))


async def web_server(ready):
    web_app = webserver.Application(client_max_size=16384)
    web_app[READY] = ready
    web_app.add_routes(routes)
    return web_app


PING_EVERY = 600


async def _send_hours_alert(bot, used_hours, limit):
    left = max(limit - used_hours, 0)
    text = (
        "<b>\u26a0\ufe0f Render Free Hours Alert</b>\n\n"
        f"Intha month use aana hours: <b>{used_hours:.1f} / {limit:.0f}</b>\n"
        f"Meedham iruppadhu: <b>{left:.1f} hrs</b> (approx)\n\n"
        "Limit mudinja Render ella free service-um suspend pannidum. "
        "Render dashboard-la workspace usage check pannunga.\n\n"
        "<i>Note: ithu bot-oda own counter (approx). Exact value Render dashboard > Billing-la paaru.</i>"
    )
    targets = [LOG_CHANNEL] + [a for a in ADMINS if isinstance(a, int)]
    for chat in targets:
        try:
            await bot.send_message(chat, text, parse_mode=enums.ParseMode.HTML)
        except Exception as e:
            logging.error(f"Hours alert send failed for {chat}: {e}")


async def _track_hours(bot):
    """Ovvoru ping-kum elapsed time add pannum, threshold thaandina oru thadava alert anuppum."""
    alert_at = float(environ.get("RENDER_HOURS_ALERT", "700"))
    limit = float(environ.get("RENDER_HOURS_LIMIT", "750"))
    others = int(environ.get("RENDER_OTHER_SERVICES", "0"))
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    meta = db.db.meta
    add = PING_EVERY * (1 + others)

    doc = await meta.find_one_and_update(
        {"_id": "render_hours", "month": month},
        {"$inc": {"seconds": add}},
        return_document=True,
    )
    if doc is None:  # puthu month (illa first time) -> reset
        await meta.replace_one(
            {"_id": "render_hours"},
            {"_id": "render_hours", "month": month, "seconds": add, "alerted": False},
            upsert=True,
        )
        doc = await meta.find_one({"_id": "render_hours"})

    used_hours = doc["seconds"] / 3600
    if used_hours >= alert_at and not doc.get("alerted"):
        await _send_hours_alert(bot, used_hours, limit)
        await meta.update_one({"_id": "render_hours"}, {"$set": {"alerted": True}})


async def usage_monitor(bot):
    """Best-effort public health check and estimated running-hours alert."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
        while True:
            await asyncio.sleep(PING_EVERY)
            if KEEP_ALIVE and RENDER_URL:
                try:
                    async with session.get(RENDER_URL + "/health") as response:
                        response.raise_for_status()
                        await response.read()
                except (aiohttp.ClientError, TimeoutError) as exc:
                    logging.warning("Public health check failed (%s)", type(exc).__name__)
            try:
                await _track_hours(bot)
            except Exception as exc:
                logging.warning("Hours tracking failed (%s)", type(exc).__name__)


async def load_settings():
    temp.MAINT_MODE, (temp.BANNED_USERS, temp.BANNED_CHATS) = await asyncio.gather(
        db.get_maintenance(), db.get_banned()
    )
    # An intentionally empty list set via /delfsub must stay empty.
    if DEFAULT_AUTH_CHANNELS:
        await db.config.update_one(
            {"_id": "auth_channels"},
            {"$setOnInsert": {"channels": DEFAULT_AUTH_CHANNELS}},
            upsert=True,
        )
    await verification.tokens.create_index("expires", expireAfterSeconds=0)
    await verification.tokens.create_index("page")
    await verification.tokens.create_index("ticket", sparse=True)
    await scheduled_deletes.jobs.create_index([("bot", 1), ("due", 1)])
    await scheduled_deletes.jobs.create_index("expires", expireAfterSeconds=0)


class Bot(Client):
    def __init__(self):
        super().__init__(
            name=SESSION,
            api_id=API_ID,
            api_hash=API_HASH,
            bot_token=BOT_TOKEN,
            workers=4,
            plugins={"root": "plugins"},
            sleep_threshold=5,
            max_concurrent_transmissions=2,
        )
        self.ready = asyncio.Event()
        self.background = set()
        self.web_app = None

    def background_task(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.background.add(task)
        task.add_done_callback(self.background.discard)

    async def start(self, **kwargs):
        self.web_app = webserver.AppRunner(await web_server(self.ready), access_log=None)
        await self.web_app.setup()
        site = webserver.TCPSite(self.web_app, "0.0.0.0", int(PORT))
        await site.start()
        logging.info("Listening on port %s, loading MongoDB settings", PORT)
        # Never start accepting updates with an empty ban list on a DB outage.
        await asyncio.wait_for(load_settings(), timeout=35)
        logging.info("Connecting to Telegram")
        for attempt in range(1, 4):
            try:
                await asyncio.wait_for(super().start(), timeout=60)
                break
            except (FloodWait, OSError, TimeoutError) as exc:
                if attempt == 3 or self.is_connected:
                    raise
                delay = exc.value + 1 if isinstance(exc, FloodWait) else 5 * attempt
                logging.warning("Telegram startup failed (%s), retry in %ss", type(exc).__name__, delay)
                await asyncio.sleep(delay)

        me = self.me
        temp.ME, temp.U_NAME, temp.B_NAME = me.id, me.username, me.first_name
        self.username = "@" + me.username
        self.ready.set()
        self.background_task(usage_monitor(self))
        self.background_task(scheduled_deletes.run(self))
        logging.info("Ready as @%s with Pyrofork %s", me.username, __version__)
        try:
            await self.send_message(
                LOG_CHANNEL, "<b>✅ Bot is Online!</b>", parse_mode=enums.ParseMode.HTML
            )
        except Exception as exc:
            logging.warning("Online notice failed (%s)", type(exc).__name__)
        return self

    async def stop(self, *args, **kwargs):
        self.ready.clear()
        for task in self.background:
            task.cancel()
        await asyncio.gather(*self.background, return_exceptions=True)
        try:
            if self.web_app:
                await self.web_app.cleanup()
            if self.is_initialized:
                await asyncio.wait_for(super().stop(*args, **kwargs), timeout=15)
            elif self.is_connected:
                await self.disconnect()
        finally:
            await mongo_client.close()
            logging.info("Bot stopped.")

    async def iter_messages(
        self, chat_id: Union[int, str], limit: int, offset: int = 0
    ) -> AsyncGenerator["types.Message", None]:
        current = offset
        while True:
            new_diff = min(200, limit - current)
            if new_diff <= 0:
                return
            messages = await self.get_messages(chat_id, list(range(current, current + new_diff)))
            for message in messages:
                yield message
            current += new_diff


async def main():
    app = Bot()
    try:
        await app.start()
        await idle()
    finally:
        await app.stop()


if __name__ == "__main__":
    try:
        loop.run_until_complete(main())
    finally:
        pending = asyncio.all_tasks(loop)
        for task in pending:
            task.cancel()
        loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        loop.close()
