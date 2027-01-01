"""Run with python -m unittest discover -s tests. No Telegram calls."""

import asyncio
from datetime import timedelta
import importlib
import os
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from aiohttp.test_utils import TestClient, TestServer

# Never read production secrets or write to the production database.
port = os.getenv("TEST_MONGO_PORT")
os.environ.update(
    API_ID="12345",
    API_HASH="test",
    BOT_TOKEN="12345:dummy",
    ADMINS="123",
    LOG_CHANNEL="-100123",
    DATABASE_URI=f"mongodb://127.0.0.1:{int(port or 27017)}",
    DATABASE_NAME="mikasa_test_" + uuid4().hex,
    COLLECTION_NAME="files",
    RENDER_URL="https://example.org",
    SHORTLINK_API="dummy",
    SHORTLINK_URL="short.example",
    VERIFY_MIN_SECONDS="15",
    VERIFY_EXPIRE="600",
    TMDB_API_KEY="",
    USE_CAPTION_FILTER="true",
    FILE_CHANNEL_SENDING_MODE="false",
    AUTH_CHANNEL="",
)

import bot
import scheduled_deletes
import verification
from database import ia_filterdb as media
from database.channel_db import add_index_channel, is_index_channel, del_index_channel
from database.connection import database, client
from plugins import autopost, pm_filter, commands, db_listener, fsub_manager
from telegram_media import edit_menu
from pyrogram.errors import (
    MessageIdInvalid,
    MessageNotModified,
    WebpageCurlFailed,
    QueryIdInvalid,
    MediaCaptionTooLong,
)


class BotTests(unittest.IsolatedAsyncioTestCase):
    def test_import_plugins(self):
        for path in Path("plugins").glob("*.py"):
            importlib.import_module(f"plugins.{path.stem}")

    async def test_curl_failure_posts_both_same_size_links(self):
        app = AsyncMock()
        app.send_photo.side_effect = WebpageCurlFailed()
        app.send_message.return_value = NS(id=123)
        key = ("One & Two", "2026", "tamil")
        file = dict(name=key[0], year=key[1], size="550MB", raw_size=1, audio="Tamil", print_q="HD")
        autopost.BATCH_DATA[key] = [dict(file, link=f"https://example.org/{i}") for i in [1, 2, 2]]
        with (
            patch.object(autopost, "BATCH_DELAY", 0),
            patch.object(autopost, "post_channels", AsyncMock(return_value={"tamil": -1001})),
            patch.object(autopost.db, "get_autopost", AsyncMock(return_value=True)),
            patch.object(
                autopost, "get_tmdb_image", AsyncMock(return_value="https://example.org/p.jpg")
            ),
        ):
            await autopost.send_batched_post(app, key)
        app.send_message.assert_awaited_once()
        self.assertEqual(
            app.send_photo.await_args.kwargs["caption"], app.send_message.await_args.kwargs["text"]
        )
        self.assertEqual(app.send_message.await_args.kwargs["text"].count("https://example.org/"), 2)
        self.assertEqual(app.send_message.await_args.kwargs["chat_id"], -1001)

    async def test_channel_save_auto_delete(self):
        app = NS(me=NS(id=88), get_chat=AsyncMock(), get_chat_member=AsyncMock())
        app.get_chat.return_value = NS(type=autopost.ChatType.CHANNEL, id=-100111)
        app.get_chat_member.return_value = NS(status=autopost.ChatMemberStatus.ADMINISTRATOR,
                                              privileges=NS(can_post_messages=True))
        confirmation = NS(id=8)
        msg = NS(id=7, command=["settamil", "-100111"], reply=AsyncMock(return_value=confirmation))
        with (
            patch.object(autopost.db, "config", AsyncMock()) as config,
            patch.object(autopost, "schedule", AsyncMock()) as schedule,
        ):
            config.find_one.return_value = {}
            await autopost.configure_channels(app, msg)
            config.update_one.assert_awaited_once()
            schedule.assert_any_await(app, msg, 15)
            schedule.assert_any_await(app, confirmation, 15)
            msg.command = ["postchannels"]
            await autopost.configure_channels(app, msg)
            msg.command = ["sethollywood", "invalid"]
            await autopost.configure_channels(app, msg)
            self.assertEqual(schedule.await_count, 2)

    def test_audio_routes(self):
        for caption, filename, route in [
            ("Tamil + Hindi + Telugu", "", "tamil"),
            ("Tamil", None, "tamil"), ("Hindi", "", "tamil"),
            ("Tamil + Malayalam", "", "tamil"),
            ("Tamil + Telugu + Hindi + English", "", "hollywood"),
            ("Film (2025)", "film_TAM_TEL_HIN_ENG_1080p.mkv", "hollywood"),
            ("English", "", "hollywood"),
            ("[Tam + Eng] Film (2025)", "", "hollywood"),
            ("Hindi + English (Subs)", "", "tamil"),
            ("Audio: Tamil | English Subtitles", "", "tamil"),
            ("Audio: Tamil + Hindi\nSubtitles: English", "ENG.mkv", "tamil"),
            ("English Vinglish (2012) Hindi", "", "tamil"),
            ("தமிழ் + மலையாளம்", "", "tamil"),
            ("Movie 720p English Subs", None, None),
            ("Multi Audio", None, None),
        ]:
            with self.subTest(caption=caption):
                self.assertEqual(autopost.audio_route(autopost.get_audio(caption, filename)), route)

    async def test_separate_posts_for_same_title(self):
        app = AsyncMock()
        app.send_message.return_value = NS(id=9)
        routes = {"tamil": -1001, "hollywood": -1002}
        with (
            patch.object(autopost, "post_channels", AsyncMock(return_value=routes)),
            patch.object(autopost.db, "get_autopost", AsyncMock(return_value=True)),
            patch.object(autopost, "BATCH_DELAY", 0),
            patch.object(autopost, "unpack_new_file_id", side_effect=lambda value: (value, "")),
            patch.object(autopost.temp, "U_NAME", "testbot", create=True),
        ):
            msg = NS(chat=NS(id=-1003), caption="Film (2025)")
            for language in ("Tamil", "Tamil+English", "Unknown"):
                await autopost.queue_post(app, msg, NS(file_id=language, file_size=100, file_name=language))
            self.assertEqual(len(autopost.BATCH_TASKS), 2)
            await asyncio.gather(*autopost.BATCH_TASKS.values())
            self.assertEqual(app.send_message.await_count, 2)
            posts = {call.kwargs["chat_id"]: call.kwargs["text"] for call in app.send_message.await_args_list}
            self.assertIn("file_Tamil'", posts[-1001])
            self.assertNotIn("file_Tamil+English", posts[-1001])
            self.assertIn("file_Tamil+English", posts[-1002])
            self.assertNotIn("file_Tamil'", posts[-1002])
            routes["hollywood"] = None
            await autopost.queue_post(app, msg, NS(file_id="x", file_size=100, file_name="English"))
            await asyncio.gather(*autopost.BATCH_TASKS.values())
            self.assertEqual(app.send_message.await_count, 2)

    async def test_fsub_buttons_and_retry(self):
        links = {i: f"https://t.me/+invite{i}" for i in range(1, 7)}
        text, markup = fsub_manager._build("Tyson", set(links), links)
        self.assertIn("Hey Tyson", text)
        self.assertEqual([len(row) for row in markup.inline_keyboard], [2, 2, 2, 1])
        self.assertEqual(markup.inline_keyboard[-1][0].callback_data, "fsub_retry")
        app = AsyncMock()
        prompt = NS(chat=NS(id=3), id=9, edit_text=AsyncMock(), delete=AsyncMock())
        query = NS(message=prompt, from_user=NS(id=3), answer=AsyncMock())
        resume = AsyncMock()
        pend = fsub_manager._Pending(app, prompt, "Tyson", resume, list(links), False)
        with (
            patch.dict(fsub_manager.PENDING, {(3, 3): pend}),
            patch.object(fsub_manager, "create_invite_links", AsyncMock(return_value=links)),
            patch.object(fsub_manager, "get_missing_channels", AsyncMock(side_effect=[[2, 3, 5], []])) as check,
            patch.object(fsub_manager, "_delete_later", AsyncMock()),
        ):
            query.from_user.id = 99
            await fsub_manager.retry_fsub(app, query)
            check.assert_not_awaited()
            query.from_user.id = 3
            await fsub_manager.retry_fsub(app, query)
            rows = prompt.edit_text.await_args.kwargs["reply_markup"].inline_keyboard
            self.assertEqual([len(row) for row in rows], [2, 1, 1])
            self.assertEqual(rows[0][0].text, "Join Channel 2")
            await fsub_manager.retry_fsub(app, query)
            await asyncio.sleep(0)
            await fsub_manager.retry_fsub(app, query)
            resume.assert_awaited_once()
            self.assertNotIn((3, 3), fsub_manager.PENDING)

    async def test_photo_success_no_duplicate(self):
        app = AsyncMock()
        await autopost.publish_post(app, "https://example.org/p.jpg", "title")
        app.send_photo.assert_awaited_once()
        app.send_message.assert_not_awaited()

    async def test_ambiguous_timeout_no_duplicate(self):
        app = AsyncMock()
        app.send_photo.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await autopost.publish_post(app, "https://example.org/p.jpg", "title")
        app.send_message.assert_not_awaited()

    async def test_no_tmdb_key(self):
        self.assertIsNone(await autopost.get_tmdb_image("One", "2026"))

    async def page(self, error, hyper=False):
        pm_filter.BUTTONS["k"] = "one"
        q = AsyncMock(data="next_123_k_10", from_user=NS(id=123), message=NS(chat=NS(id=123)))
        edit = q.edit_message_text if hyper else q.edit_message_reply_markup
        edit.side_effect = error
        files = [NS(file_id="abc", file_name="example", file_size=1234)]
        with (
            patch.object(pm_filter, "HYPER_MODE", hyper),
            patch("utils.get_missing_channels", AsyncMock(return_value=[])),
            patch.object(pm_filter, "get_search_results", AsyncMock(return_value=(files, "", 11))),
            patch.object(pm_filter, "get_settings", AsyncMock(return_value={"button": True})),
        ):
            await pm_filter.next_page(None, q)
        edit.assert_awaited_once()
        return q

    async def test_deleted_page(self):
        for hyper in [False, True]:
            q = await self.page(MessageIdInvalid(), hyper)
            self.assertNotIn("k", pm_filter.BUTTONS)
            q.answer.assert_awaited_once_with(pm_filter.EXPIRED, show_alert=True)

    async def test_unchanged_page(self):
        q = await self.page(MessageNotModified())
        q.answer.assert_awaited_once_with()
        self.assertIn("k", pm_filter.BUTTONS)

    async def test_navigation_and_old_callback(self):
        q = await self.page(None)
        buttons = q.edit_message_reply_markup.await_args.kwargs["reply_markup"].inline_keyboard
        self.assertEqual(buttons[-2][0].callback_data, "next_123_k_0")
        q.data = "next_123_k_-1"
        q.answer.side_effect = QueryIdInvalid()
        await pm_filter.next_page(None, q)
        q.edit_message_reply_markup.assert_awaited_once()

    async def test_non_owner(self):
        q = AsyncMock(data="next_123_k_10", from_user=NS(id=999), message=NS())
        await pm_filter.next_page(None, q)
        q.answer.assert_awaited_once_with(pm_filter.NOT_YOUR_MSG, show_alert=True)

    async def test_protected_caption_retry(self):
        app = AsyncMock()
        app.send_cached_media.side_effect = [MediaCaptionTooLong(), NS(id=1)]
        with patch.object(
            commands.db, "get_autodelete_settings", AsyncMock(return_value={"enabled": False})
        ):
            await commands.send_file_to_user(app, 123, "abc", True, "One", "1 MB")
        self.assertEqual(app.send_cached_media.await_count, 2)
        self.assertTrue(
            all(call.kwargs["protect_content"] for call in app.send_cached_media.await_args_list)
        )

    async def test_refresh_indexes_once(self):
        app = AsyncMock()
        msg = NS(chat=NS(id=-10042), id=123, media=NS(value="video"), video=NS(), caption="before")
        fresh = NS(media=msg.media, video=NS(), caption="updated")
        app.get_messages.return_value = fresh
        with (
            patch.object(db_listener, "is_index_channel", AsyncMock(return_value=True)),
            patch.object(db_listener, "save_file", AsyncMock(return_value=(True, 1))) as save,
            patch.object(autopost, "queue_post", AsyncMock()) as post,
            patch("asyncio.sleep", AsyncMock()),
        ):
            await db_listener.index_message(app, msg, True)
        save.assert_awaited_once_with(fresh.video)
        self.assertEqual(fresh.video.caption, "updated")
        post.assert_awaited_once_with(app, fresh, fresh.video)

    async def test_menu_uses_existing_image_on_rejection(self):
        query = AsyncMock()
        query.message.edit_media.side_effect = WebpageCurlFailed()
        await edit_menu(query, "https://example.org/image.jpg", "help", None)
        query.message.edit_caption.assert_awaited_once()

    async def test_blank_search_does_not_query_mongo(self):
        with patch.object(media, "media_collection") as collection:
            self.assertEqual(await media.get_search_results("  "), ([], "", 0))
            collection.count_documents.assert_not_called()

    async def test_http(self):
        ready = asyncio.Event()
        async with TestClient(TestServer(await bot.web_server(ready))) as http:
            self.assertEqual((await http.get("/health")).status, 503)
            ready.set()
            self.assertEqual((await http.head("/health")).status, 200)
            self.assertEqual(await (await http.get("/")).text(), "OK")
            self.assertEqual((await http.get("/verify?code=bad")).status, 400)
            url = "/verify?code=" + "x" * 32
            with patch.object(verification, "available", AsyncMock(return_value=False)):
                self.assertEqual((await http.get(url)).status, 410)
            with patch.object(verification, "available", AsyncMock(return_value=True)):
                resp = await http.get(url)
                self.assertEqual(resp.status, 200)
                self.assertIn("no-store", resp.headers["Cache-Control"])
                html = await resp.text()
                self.assertIn("const view = 'check'", html)
                self.assertNotIn("atob(", html)
                self.assertNotIn("t.me/", html)
                self.assertNotIn("arolinks.com", html)
                self.assertNotIn("__DESTINATION_BASE64__", html)
                self.assertIn('action="/verify/continue"', html)
                cookie = resp.cookies[bot._BROWSER_COOKIE]
                self.assertTrue(cookie["httponly"] and cookie["secure"])
                self.assertEqual(cookie["samesite"], "Lax")

    async def test_no_direct_link_on_api_failure(self):
        with patch.object(verification, "SHORTLINK_API", ""):
            self.assertIsNone(await verification.issue_link("demo", 1, "file_a"))
            self.assertIsNone(
                await verification.short_link("https://example.org/verify/return?ticket=secret")
            )
        with patch("verification.aiohttp.ClientSession", side_effect=TimeoutError):
            self.assertIsNone(
                await verification.short_link("https://example.org/verify/return?ticket=secret")
            )

    async def test_shortener_response(self):
        callback = "https://example.org/verify/return?ticket=secret"
        for raw, expected in [
            ('{"shortenedUrl":"https://short.example/x"}', "https://short.example/x"),
            ("https://short.example/test", "https://short.example/test"),
            ("http://short.example/test", None),
            (callback, None),
            ("https://t.me/demo", None),
            ("https://user@bad.example/", None),
            ("not a link", None),
        ]:
            with patch("verification.aiohttp.ClientSession") as mock:
                session = mock.return_value.__aenter__.return_value
                session.get = unittest.mock.MagicMock()
                response = session.get.return_value.__aenter__.return_value
                response.status = 200
                response.text = AsyncMock(return_value=raw)
                self.assertEqual(await verification.short_link(callback), expected)
                self.assertFalse(session.get.call_args.kwargs["allow_redirects"])

    async def test_manual_handoff_rejects_bad_requests(self):
        async with TestClient(TestServer(await bot.web_server(asyncio.Event()))) as http:
            self.assertEqual((await http.get("/verify/continue")).status, 405)
            self.assertEqual((await http.post("/verify/continue", data={"code": "a" * 32})).status, 403)
            self.assertEqual((await http.head("/verify/return?ticket=" + "o" * 32)).status, 405)
            self.assertEqual((await http.get("/verify/return?ticket=" + "o" * 32)).status, 403)
            with patch.object(verification, "begin_visit", AsyncMock()) as begin:
                r = await http.post(
                    "/verify/continue",
                    data={"code": "a" * 32},
                    cookies={bot._BROWSER_COOKIE: "b" * 32},
                    headers={"Sec-Fetch-Site": "cross-site"},
                )
                self.assertEqual(r.status, 403)
                begin.assert_not_called()


@unittest.skipUnless(port, "set TEST_MONGO_PORT for an isolated local MongoDB")
class MongoTests(unittest.IsolatedAsyncioTestCase):
    async def test_integration(self):
        try:
            await bot.load_settings()
            admin = NS(command=["settamil", "-100111"], chat=NS(id=987), id=10, reply=AsyncMock())
            admin.reply.side_effect = lambda text: NS(chat=admin.chat, id=admin.id + 1)
            app = NS(me=NS(id=88), get_chat=AsyncMock(), get_chat_member=AsyncMock())
            app.get_chat.side_effect = lambda peer: NS(type=autopost.ChatType.CHANNEL, id=peer)
            permission = NS(can_post_messages=True)
            app.get_chat_member.return_value = NS(status=autopost.ChatMemberStatus.ADMINISTRATOR,
                                                  privileges=permission)
            self.assertIsNone((await autopost.post_channels(app))["hollywood"])
            await autopost.configure_channels(app, admin)
            admin.id = 12
            admin.command = ["sethollywood", "-100222"]
            await autopost.configure_channels(app, admin)
            admin.id = 14
            admin.command = ["settamil", "-100333"]
            await autopost.configure_channels(app, admin)
            admin.id = 16
            admin.command = ["sethollywood", "-100333"]
            await autopost.configure_channels(app, admin)
            permission.can_post_messages = False
            admin.command = ["settamil", "-100444"]
            await autopost.configure_channels(app, admin)
            self.assertEqual(await autopost.post_channels(NS(me=app.me)), {"tamil": -100333, "hollywood": -100222})
            admin.command = ["settamil", "off"]
            await autopost.configure_channels(app, admin)
            self.assertEqual(await autopost.post_channels(app), {"tamil": None, "hollywood": -100222})

            # Only the three successful ID writes should create deletion jobs.
            jobs = scheduled_deletes.jobs
            pending = await jobs.find({"bot": 88}).to_list(length=10)
            self.assertEqual({(j["chat"], j["message"]) for j in pending},
                             {(987, i) for i in range(10, 16)})
            await jobs.update_many({"bot": 88}, {"$set": {"due": verification.now() - timedelta(seconds=1)}})
            restarted = NS(me=app.me, delete_messages=AsyncMock())
            for _ in range(6):
                await scheduled_deletes.process_next(restarted)
            self.assertEqual({c.args for c in restarted.delete_messages.await_args_list},
                             {(987, i) for i in range(10, 16)})
            self.assertEqual(await autopost.post_channels(restarted), {"tamil": None, "hollywood": -100222})

            await add_index_channel(-10023)
            self.assertTrue(await is_index_channel(-10023))
            await del_index_channel(-10023)
            self.assertFalse(await is_index_channel(-10023))
            file = NS(
                file_id="test",
                file_name="First.Movie.2026",
                file_size=100,
                caption="Tamil",
                file_type="video",
                mime_type="video/mp4",
            )
            with patch.object(media, "unpack_new_file_id", return_value=("abc_defg-hij", "ref001")):
                self.assertEqual(await media.save_file(file), (True, 1))
                file.caption = "new caption"
                self.assertEqual(await media.save_file(file), (False, 0))
            self.assertEqual(
                (await media.get_file_details("filep_abc_defg-hij"))[0].caption, "new caption"
            )
            self.assertEqual((await media.get_file_details("ref001"))[0].file_name, "First Movie 2026")
            await media.media_collection.insert_many(
                [dict(_id=f"doc{i}", file_name="First Movie", file_size=100) for i in range(10)]
            )
            files, offset, count = await media.get_search_results("First")
            self.assertEqual((len(files), offset, count), (10, 10, 11))
            last, end, count = await media.get_search_results("First", offset=offset)
            self.assertEqual((len(last), end, count), (1, "", 11))
            self.assertNotIn(last[0].file_id, {f.file_id for f in files})
            self.assertEqual((await media.get_search_results("new caption"))[2], 1)
            self.assertEqual((await media.get_search_results("   "))[2], 0)
            self.assertTrue(await media.get_movie_list())

            url = await verification.issue_link("demo", 123, "filep_abc_defg-hij")
            page = url.split("code=")[1]
            token = (await verification.tokens.find_one({"page": page}))["_id"]
            self.assertIsNone(await verification.redeem(token, 123))
            provider = AsyncMock(return_value="https://short.example/abc")
            async with TestClient(TestServer(await bot.web_server(asyncio.Event()))) as http:
                with patch.object(verification, "short_link", provider):
                    for method in [http.head, http.get, http.get]:
                        resp = await method("/verify?code=" + page)
                        self.assertEqual(resp.status, 200)
                        self.assertNotIn("short.example", await resp.text())
                    provider.assert_not_awaited()
                    browser = resp.cookies[bot._BROWSER_COOKIE].value
                    cookies = {bot._BROWSER_COOKIE: browser}

                    async def post():
                        return await http.post(
                            "/verify/continue",
                            data={"code": page},
                            cookies=cookies,
                            allow_redirects=False,
                        )

                    with patch.object(verification, "short_link", AsyncMock(return_value=None)):
                        error = await post()
                        self.assertEqual(error.status, 503)
                        self.assertNotIn("Location", error.headers)
                        self.assertTrue(await verification.available(page))
                    openings = await asyncio.gather(post(), post())
                    self.assertCountEqual([r.status for r in openings], [303, 410])
                    redirect = next(r for r in openings if r.status == 303)
                    self.assertEqual(redirect.headers["Location"], "https://short.example/abc")
                    self.assertIn("no-store", redirect.headers["Cache-Control"])
                    provider.assert_awaited_once()
                    callback = provider.await_args.args[0]
                    self.assertNotIn(token, callback)
                    self.assertNotIn("t.me", callback)
                    path = callback.removeprefix("https://example.org")
                    self.assertEqual((await http.get("/verify?code=" + page)).status, 410)

                    async def finish(key):
                        return await http.get(
                            path, cookies={bot._BROWSER_COOKIE: key}, allow_redirects=False
                        )

                    self.assertEqual((await finish("z" * 32)).status, 403)
                    self.assertEqual((await finish(browser)).status, 429)
                    self.assertIsNone(await verification.redeem(token, 123))
                    later = verification.now() + timedelta(seconds=16)
                    with patch.object(verification, "now", return_value=later):
                        self.assertEqual((await finish("z" * 32)).status, 403)
                        results = await asyncio.gather(finish(browser), finish(browser))
                        self.assertCountEqual([r.status for r in results], [303, 403])
                        tg = next(r.headers["Location"] for r in results if r.status == 303)
                        self.assertEqual(tg, "https://t.me/demo?start=verify_" + token)
                        self.assertLessEqual(len(tg.split("start=")[1]), 64)
                    self.assertIsNone(await verification.redeem(token, 999))
                    res = await asyncio.gather(
                        verification.redeem(token, 123), verification.redeem(token, 123)
                    )
                    self.assertCountEqual(res, ["filep_abc_defg-hij", None])

            with patch.object(verification, "VERIFY_EXPIRE", 20):
                url = await verification.issue_link("demo", 123, "expired")
            with patch.object(
                verification, "now", return_value=verification.now() + timedelta(seconds=21)
            ):
                self.assertFalse(await verification.available(url.split("code=")[1]))
            # Follow an actual /start through verification back to the protected file.
            from pyrogram import enums

            app = AsyncMock()
            request = AsyncMock(
                chat=NS(type=enums.ChatType.PRIVATE),
                from_user=NS(id=7123, first_name="Demo", mention="Demo"),
            )
            request.command = ["start", "filep_abc_defg-hij"]
            bot.temp.U_NAME = "demo"
            with (
                patch.object(commands, "fsub_gate", AsyncMock(return_value=False)),
                patch.object(commands, "IS_VERIFY", True),
                patch.object(commands, "send_file_to_user", AsyncMock()) as send,
            ):
                await commands.start(app, request)
                send.assert_not_awaited()
                link = await verification.tokens.find_one({"user": 7123})
                browser = verification.new_code()
                with (
                    patch.object(
                        verification, "short_link", AsyncMock(return_value="https://short.example/demo")
                    ),
                    patch.object(verification, "MIN_SECONDS", 0),
                ):
                    await verification.begin_visit(link["page"], browser)
                    ticket = (await verification.tokens.find_one({"user": 7123}))["ticket"]
                    status, url = await verification.finish_visit(ticket, browser)
                    self.assertEqual(status, "redirect")
                request.command = ["start", url.split("start=")[1]]
                await commands.start(app, request)
                send.assert_awaited_once()
                self.assertTrue(send.await_args.kwargs["protect_content_flag"])
                self.assertEqual(send.await_args.kwargs["file_id"], "abc_defg-hij")
                await commands.start(app, request)
                send.assert_awaited_once()

            app = NS(me=NS(id=123), delete_messages=AsyncMock())
            await scheduled_deletes.schedule(app, NS(id=12, chat=NS(id=1234)), 0)
            other = NS(me=app.me, delete_messages=AsyncMock())
            await scheduled_deletes.process_next(other)
            other.delete_messages.assert_awaited_once_with(1234, 12)
            self.assertEqual(await scheduled_deletes.jobs.count_documents({}), 0)
        finally:
            await client.drop_database(database.name)
            await client.close()
