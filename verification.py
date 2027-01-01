"""Single-use verification. The shortener receives only a browser-bound return URL."""

import json
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import aiohttp

from database.connection import database
from info import RENDER_URL, SHORTLINK_API, SHORTLINK_URL, VERIFY_EXPIRE

tokens = database.verification_links
logger = logging.getLogger(__name__)
MIN_SECONDS = max(0, int(os.environ.get("VERIFY_MIN_SECONDS", "15")))
CODE = re.compile(r"[A-Za-z0-9_-]{32}")


def new_code():
    return secrets.token_urlsafe(24)


def now():
    return datetime.now(timezone.utc)


def safe_url(value):
    """Only server-configured or provider-issued HTTPS URLs are eligible."""
    try:
        if (
            not isinstance(value, str)
            or len(value) > 4096
            or "\\" in value
            or any(ord(ch) < 33 or ord(ch) == 127 for ch in value)
        ):
            return False
        u = urlsplit(value)
        return bool(u.scheme == "https" and u.hostname and u.username is None and u.port in (443, None))
    except ValueError:
        return False


def provider_url():
    return "https://" + SHORTLINK_URL.strip().removeprefix("https://").rstrip("/")


def configured():
    return (
        bool(SHORTLINK_API.strip() and SHORTLINK_URL.strip())
        and safe_url(RENDER_URL)
        and safe_url(provider_url())
        and VERIFY_EXPIRE > MIN_SECONDS
    )


async def short_link(callback):
    """Never fall back to the callback or a direct Telegram link on failure."""
    if not configured():
        return None
    params = {"api": SHORTLINK_API, "url": callback, "format": "text"}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
            async with session.get(
                provider_url() + "/api", params=params, allow_redirects=False
            ) as response:
                if response.status != 200:
                    logger.warning("Shortener returned HTTP %d", response.status)
                    return None
                raw = (await response.text()).strip()
        target = json.loads(raw).get("shortenedUrl") if raw.startswith("{") else raw.strip('"')
        if safe_url(target):
            host = urlsplit(target).hostname.rstrip(".")
            if host not in {urlsplit(RENDER_URL).hostname, "telegram.me", "t.me"}:
                return target
    except (aiohttp.ClientError, TimeoutError, ValueError, AttributeError) as exc:
        logger.warning("Shortener request failed (%s)", type(exc).__name__)
    return None


async def issue_link(username, user_id, payload):
    if not configured():
        logger.warning(
            "Verification requires a public HTTPS URL, shortener credentials and a valid lifetime"
        )
        return None
    page = new_code()
    await tokens.insert_one(
        {
            "_id": new_code(),
            "page": page,
            "state": "issued",
            "username": username,
            "user": user_id,
            "file": payload,
            "expires": now() + timedelta(seconds=VERIFY_EXPIRE),
        }
    )
    return f"{RENDER_URL}/verify?code={page}"


async def available(page):
    return (
        await tokens.find_one({"page": page, "state": "issued", "expires": {"$gt": now()}}, {"_id": 1})
        is not None
    )


async def begin_visit(page, browser):
    """One POST claims the page. Link previews and duplicate clicks cannot open visits."""
    ticket = new_code()
    claimed = await tokens.find_one_and_update(
        {"page": page, "state": "issued", "expires": {"$gt": now() + timedelta(seconds=MIN_SECONDS)}},
        {"$set": {"state": "creating", "ticket": ticket}},
        projection={"_id": 1},
    )
    if not claimed:
        return "expired", None
    claim = {"_id": claimed["_id"], "ticket": ticket, "state": "creating"}
    target = await short_link(f"{RENDER_URL}/verify/return?ticket={ticket}")
    if not target:
        await tokens.update_one(claim, {"$set": {"state": "issued"}, "$unset": {"ticket": ""}})
        return "unavailable", None
    ready = now() + timedelta(seconds=MIN_SECONDS)
    result = await tokens.update_one(
        {**claim, "expires": {"$gt": ready}},
        {"$set": {"state": "visiting", "browser": browser, "ready_at": ready}, "$unset": {"page": ""}},
    )
    return ("redirect", target) if result.modified_count else ("expired", None)


async def finish_visit(ticket, browser):
    """A shared return link alone cannot mint a Telegram grant."""
    current = now()
    visit = {"ticket": ticket, "state": "visiting", "browser": browser, "expires": {"$gt": current}}
    doc = await tokens.find_one_and_update(
        {**visit, "ready_at": {"$lte": current}},
        {"$set": {"state": "ready"}, "$unset": {"browser": "", "ticket": "", "ready_at": ""}},
        projection={"username": 1},
    )
    if doc:
        return "redirect", f"https://t.me/{doc['username']}?start=verify_{doc['_id']}"
    if await tokens.find_one({**visit, "ready_at": {"$gt": current}}, {"_id": 1}):
        return "early", None
    return "mismatch", None


async def redeem(token, user_id):
    if not CODE.fullmatch(token):
        return None
    doc = await tokens.find_one_and_delete(
        {
            "_id": token,
            "state": "ready",
            "user": user_id,
            "expires": {"$gt": now()},
        }
    )
    return doc["file"] if doc else None
