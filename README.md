<!-- **[Render Free deployment and upgrade guide](RENDER.md)** -->

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&height=240&color=0:0f2027,50:203a43,100:2c5364&text=Goku%20Stark%20Auto%20Filter%20Bot&fontSize=56&fontColor=ffffff&fontAlign=50&fontAlignY=40&animation=fadeIn&desc=Index%20%E2%80%A2%20Search%20%E2%80%A2%20Verify%20%E2%80%A2%20Autopost&descSize=22&descAlign=50&descAlignY=64" alt="Goku Stark Auto Filter Bot" width="100%" />

<a href="https://github.com/goku2203/my-data-app">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=24&duration=3000&pause=800&color=38BDF8&center=true&vCenter=true&width=700&height=50&lines=Fast+%E2%9A%A1+Smart+%F0%9F%A7%A0+Automated+%F0%9F%A4%96;Auto+Force-Subscribe+%F0%9F%94%92;Index+%E2%80%A2+Search+%E2%80%A2+Verify+%E2%80%A2+Autopost;Powered+by+Pyrofork+%2B+MongoDB+%F0%9F%9A%80" alt="Typing animation" />
</a>

<p>
  A fast Telegram bot for <b>file indexing, smart search, verification and channel automation</b>.<br/>
  Built with Pyrofork + MongoDB, deployed on Render.
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Pyrofork-2.3-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Pyrofork" />
  <img src="https://img.shields.io/badge/MongoDB-Database-47A248?style=for-the-badge&logo=mongodb&logoColor=white" alt="MongoDB" />
  <img src="https://img.shields.io/badge/Render-Deploy-46E3B7?style=for-the-badge&logo=render&logoColor=white" alt="Render" />
  <img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
</p>

<p>
  <a href="#-features">Features</a> •
  <a href="#-whats-new">What's New</a> •
  <a href="#-project-structure">Structure</a> •
  <a href="#-environment-variables">Variables</a> •
  <a href="#-deployment">Deploy</a> •
  <a href="#-commands">Commands</a>
</p>

</div>

---

## ✨ Features

| | |
|---|---|
| 🔎 **Smart Search** | Auto filter in groups and PM, with spell-check suggestions |
| 🗂️ **File Indexing** | Save files from your database channels straight into MongoDB |
| ✅ **Verification** | Web verify page (`/verify`) + shortlink. The pending file is delivered right after verifying |
| 🤖 **Autopost** | Groups files by title, detects year / audio / quality / size, adds a TMDB poster and posts to your updates channel |
| 🔔 **New File Alerts** | Clean "added" alerts in your alert channel with a duplicate guard |
| 📢 **Force Subscribe** | Multiple channels, join-request support, auto-unlock after joining, re-check if a user leaves |
| 📊 **Live Status** | `/stats` dashboard: uptime, users, groups, files, DB usage, CPU and RAM |
| 🗑️ **Auto Delete** | Sent files are removed after a set time |
| 💎 **Premium Menu** | Plans and payment flow inside the bot |
| **Render Free** | Readiness endpoint, optional health checks and restart recovery for file deletions |

---

## 🔒 Force Subscribe

```text
User sends a name / opens a link
        │
        ├─ joined all channels ─────► result / file instantly
        │
        └─ missing any channel ─────► FSub page (only missing channels get a button)
                                          │
                                          ▼
                              user joins → auto unlock → search / file continues
```

- Bot must be **admin** (with *Invite Users*) in every FSub channel.
- `REQUEST_FSUB_MODE=True` uses join-request links, `False` uses direct join.
- Timings (`FSUB_PM_TTL`, `FSUB_GROUP_TTL`, `FSUB_DONE_DELETE`) are at the top of `plugins/fsub_manager.py`.

---

## 🆕 What's New

- 🔒 **New Force Subscribe page** – text-only, small-caps design with *Channel 1, 2, 3…* buttons (no Try Again)
- ⚡ **Auto unlock** – after the user joins, a small message appears for 10 seconds and the search or file continues automatically
- 🚪 **Works everywhere** – group search, bot PM, `/start` and autopost links all show the FSub page first
- 🔁 **Leave detection** – if a user leaves any channel, the FSub page comes back on the next search
- 🧹 **Group clean-up** – unjoined prompts and the user's message are auto-deleted
- 🛡️ **Safer links** – cached invite links, and a channel the bot can't access is skipped instead of blocking users
- 🆕 **New channel** – `/addfsub` checks the bot is admin first, then applies to everyone immediately
- 🐛 **Verify fix** – after verification the user gets their file instead of *File Not Found*
- 🌐 **Web server** – `/` and `/health` for Render, `/verify` for the verification page
- 🛠️ **`/vsettings`** – change verify mode and duration from inside Telegram
- 🤖 **Autopost** – `/autopost` ON/OFF with batched posts and TMDB posters
- 🔔 **New file alerts** – separate channels for movies, anime, requests and cam prints
- 📊 **New `/stats` dashboard** – refresh button, auto-closes after 10 minutes
- 🧹 **`/cleandb` and `/scanmovie`** – remove cam prints, check HD vs cam files
- **Restart recovery** – verification links and scheduled file deletions use MongoDB
- 🕛 **No forced restart** – the automatic midnight restart is removed; `/restart` still works
- 🖼️ **Poster fallback** – if Telegram rejects a poster, the post goes out as text
- 🎨 **README** – commands, variables and structure brought up to date

---

## 📁 Project Structure

```text
my-data-app/
├── bot.py              # Entry point + web server + keep-alive
├── info.py             # All settings (environment variables)
├── Script.py           # Bot texts
├── utils.py            # Helpers
├── verification.py     # Single-use, browser-bound verification links
├── scheduled_deletes.py # Auto-deletes that survive restarts
├── telegram_media.py   # Text fallback for rejected posters
├── verify.html         # Verification page
├── database/           # MongoDB layers
│   ├── ia_filterdb.py      # Files + search
│   ├── users_chats_db.py   # Users, chats, bans, settings
│   ├── channel_db.py       # Index channels
│   └── connection.py       # Shared PyMongo client
├── plugins/            # Bot features
│   ├── commands.py         # /start, file delivery, verify flow
│   ├── pm_filter.py        # Auto filter
│   ├── autopost.py         # Autopost to updates channel
│   ├── new_alert.py        # New file alerts
│   ├── db_listener.py      # Live saving of new files
│   ├── index.py            # Channel indexing
│   ├── index_channels.py   # /addindex, /delindex, /listindex
│   ├── setphoto.py         # Change the poster of an autopost
│   ├── system_cmds.py      # /ping, /restart
│   ├── status.py           # /stats dashboard
│   ├── admin_commands.py   # /admin, /vstats, /vsettings
│   ├── group_manager.py    # Groups, ban / unban, users
│   ├── fsub_manager.py     # Force subscribe
│   ├── join_request.py     # Join request tracking
│   ├── deletefiles.py      # Delete / scan files
│   ├── db_cleaner.py       # Cam print cleaner
│   ├── movies_series.py    # /movies, /series
│   ├── premium.py          # Premium plans
│   └── ...                 # menu, welcome, broadcast, etc.
├── tests/              # Unit and integration tests
├── Dockerfile
├── logging.conf
├── render.yaml
├── requirements.txt
└── RENDER.md
```

---

## 🔧 Environment Variables

Set these in Render → *Environment* or export them in your shell. Docker supports `--env-file .env`. Never commit real keys.

### Required

| Variable | Description |
|---|---|
| `API_ID`, `API_HASH` | From [my.telegram.org](https://my.telegram.org/apps) |
| `BOT_TOKEN` | From [@BotFather](https://t.me/BotFather) |
| `DATABASE_URI` | MongoDB connection string |
| `ADMINS` | Admin user IDs (space-separated) |
| `LOG_CHANNEL` | Channel for bot logs |

With verification enabled (default), set `SHORTLINK_URL` and `SHORTLINK_API` and use a public HTTPS base URL. Render supplies this automatically. The verification page now requires a manual Continue click and a return in the same browser. See [RENDER.md](RENDER.md) for limits and upgrade steps.

### Optional

| Variable | Description |
|---|---|
| `CHANNELS` | Channel IDs to index (space-separated) |
| `DATABASE_NAME`, `COLLECTION_NAME` | Defaults: `Cluster0`, `mn_files` |
| `BOT_USERNAME`, `SUPPORT_CHAT` | Your bot username and support link |
| `KEEP_ALIVE` | Self health check, default `True` |
| `VERIFY_MIN_SECONDS` | Minimum seconds before a verification return, default 15 |
| `PROTECT_CONTENT` | Block forwarding of sent files, default `False` |
| `FILE_CHANNELS` | File source channels |
| `AUTH_CHANNEL` | Force-subscribe channel IDs (used only when none are saved via `/addfsub`) |
| `REQUEST_FSUB_MODE` | `True` = join-request links, `False` = direct join |
| `IS_VERIFY`, `VERIFY_EXPIRE`, `VERIFY_LOG_CHANNEL` | Verification system |
| `TMDB_API_KEY` | Posters for autopost |
| `UPDATES_CHANNEL` | Where autopost publishes |
| `MOVIE_DB_CHANNEL`, `ANIME_CHANNEL_ID`, `USER_REQ_DB_CHANNEL`, `CAM_DB_CHANNEL` | Source channels |
| `ALERT_LOG_CHANNEL_ID`, `MISSING_LOG_CHANNEL` | Alert and missing logs |
| `FILE_AUTO_DELETE_SECONDS` | Delay before sent files are deleted |
| `RENDER_URL` | Your Render URL, optional override for verification and public health checks |
| `PORT` | Set automatically by Render |

> Channel IDs, `BOT_USERNAME` and `SUPPORT_CHAT` have built-in defaults in `info.py`. Set your own values if you fork this project.

Most defaults are in [`info.py`](info.py). See [RENDER.md](RENDER.md) for the rest.

---

## 🚀 Deployment

### ☁️ Render (recommended)

Follow [RENDER.md](RENDER.md) to update the existing service or launch a new Blueprint. Render Free can sleep after 15 minutes without incoming traffic. Old verification links must be requested again.

### 🐳 Docker

```bash
docker build -t my-data-app .
docker run -d --env-file .env -e PORT=10000 -p 10000:10000 my-data-app
```

### 🖥️ VPS / Local

```bash
pip3 install -U -r requirements.txt
python3 bot.py
```

> Requires **Python 3.12**. Export the environment variables before starting.

### 🧪 Tests

```bash
python -m unittest discover -s tests -v
```

---

## 💬 Commands

### 👤 Users

| Command | Description |
|---|---|
| `/start` | Start the bot |
| `/movies`, `/series` | Recently added items |
| `/plan` | Premium plans |

### 👥 Group admins

| Command | Description |
|---|---|
| `/set_template <template>` | Set the group's template (bot admins can also use it in PM) |

### 👑 Admins

| Command | Description |
|---|---|
| `/admin` | Admin command menu |
| `/stats`, `/status` | Live status dashboard |
| `/autopost` | Turn autopost ON / OFF |
| `/vsettings`, `/vstats` | Verify settings and stats |
| `/settings` | Auto-filter settings |
| `/deletefiles` (`/d`), `/cleandb` (`/c`), `/scanmovie` (`/s`) | File management |
| `/delete` | Reply to a file to remove it from the database |
| `/addindex`, `/delindex`, `/listindex` | Autopost source channels |
| `/setskip` | Set the skip number for indexing |
| `/setphoto` (`/set`) | Change an autopost poster |
| `/clear_join_users` | Clear stored join requests |
| `/addfsub`, `/delfsub`, `/listfsub`, `/fsubrefresh` | Force-subscribe channels and links |
| `/broadcast` | Message all users |
| `/ban`, `/unban`, `/enable`, `/disable`, `/leave` | User and chat control |
| `/ping`, `/logs`, `/restart` | System tools |

---

## ⚖️ License & Disclaimer

Released under the [LICENSE](LICENSE). Built on open-source Telegram bot work and [Pyrofork](https://github.com/Mayuri-Chan/pyrofork).

You are responsible for the content you index, store or share. Use only files you have the right to distribute and follow Telegram's Terms of Service.

---

<div align="center">

### 💜 Made by **Goku Stark**

<a href="https://github.com/goku2203">
  <img src="https://img.shields.io/badge/GitHub-goku2203-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub" />
</a>

⭐ If this project helped you, drop a star!

<img src="https://capsule-render.vercel.app/api?type=waving&height=100&color=0:0f2027,50:203a43,100:2c5364&section=footer" alt="footer" width="100%" />

</div>
