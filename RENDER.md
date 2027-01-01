# Render Free deployment

## Existing service

1. Back up the current Git revision. Extract the ZIP and copy its contents to the root of the branch connected to the existing Render web service. Keep the original environment variables in Render. Do not upload the exported text, logs, session files or secrets.
2. Use **Docker**, instance type **Free**, one instance, health check **/health**. Leave the Docker command override empty. The image starts `python bot.py` on `0.0.0.0:$PORT`. Render provides `PORT` and `RENDER_EXTERNAL_URL`. Clear a stale `RENDER_URL` override if the domain has changed.
3. Check the variables below before deploying. Keep the **same MongoDB database and collection names**. No re-index or data reset is required. MongoDB must allow the Render service to connect, read, write and create indexes. MongoDB 8 was used for local integration tests.
4. Push the updated files to the connected branch. Use **Manual Deploy → Deploy latest commit** if auto-deploy is disabled. Avoid running two services with the same bot token.
5. Look for `Ready as @...` in Logs, then open `https://<your-service>.onrender.com/health`. Expect `200 OK`. An early `503` is normal while MongoDB settings and Telegram are loading. A persistent failure needs attention in Render Logs and Events.
6. Check `/start`, `/ping`, `/listindex`, `/autopost`, a search with two pages and a new verification link. Use `/addindex -100...` in the bot's private chat to register an autopost source if it is missing. Give the bot the required Telegram channel permissions.

For a **new** service, push the files to a Git repository and choose **New → Blueprint** in Render. Select this repository and fill in the prompts from [render.yaml](render.yaml). The Blueprint uses Singapore. Existing manual web services keep their settings.

## Configuration

| Variable | What to enter |
|---|---|
| `API_ID`, `API_HASH`, `BOT_TOKEN` | Telegram credentials from my.telegram.org and BotFather |
| `DATABASE_URI` | MongoDB URI, stored only in Render |
| `DATABASE_NAME`, `COLLECTION_NAME` | Defaults are `Cluster0` and `mn_files` |
| `ADMINS` | Space-separated Telegram user IDs |
| `LOG_CHANNEL`, `VERIFY_LOG_CHANNEL` | Private log channel IDs. Verification logs default to `LOG_CHANNEL` |
| `CHANNELS`, `UPDATES_CHANNEL` | Source IDs separated by spaces and a single destination ID. The Blueprint prompts for both. Use `/addindex` for autopost sources |
| `MOVIE_DB_CHANNEL`, `USER_REQ_DB_CHANNEL`, `CAM_DB_CHANNEL`, `ANIME_CHANNEL_ID` | Review source routing in [info.py](info.py). Configured movie, user request and CAM sources get a delayed caption refresh. Anime and user request sources skip autopost |
| `ALERT_LOG_CHANNEL_ID`, `MISSING_LOG_CHANNEL`, `FILE_CHANNELS` | Check the original account-specific defaults before using a different bot |
| `AUTH_CHANNEL` | Optional initial force-subscribe IDs. After first setup use `/addfsub`, `/delfsub` and `/listfsub` |
| `IS_VERIFY`, `VERIFY_EXPIRE` | Verification defaults on. Each link lasts 600 seconds by default. Verified access hours are controlled separately with `/vsettings` |
| `SHORTLINK_URL`, `SHORTLINK_API` | Required when `IS_VERIFY=True`. Use the provider API domain (default `arolinks.com`) and API key. On failure, users can retry. No direct Telegram fallback is offered |
| `VERIFY_MIN_SECONDS` | Minimum delay from handoff to return in seconds, default 15. Keep it below `VERIFY_EXPIRE`. Adjust for the actual provider completion time |
| `TMDB_API_KEY` | Optional. Without a poster, the bot posts text with the same links |
| `KEEP_ALIVE` | Defaults to `True` to preserve the existing public health check, now once per 10 minutes. Set to `False` to disable self-requests |
| `RENDER_HOURS_ALERT`, `RENDER_HOURS_LIMIT`, `RENDER_OTHER_SERVICES` | Optional rough usage alert. Defaults are 700, 750 and 0. Render Billing is authoritative |

Keep the original channel links and payment details only if they belong to your deployment. Review `Script.py` and the menus before using another account.

## Verification update

Upload the complete release in one commit. Check that `Dockerfile` starts with `FROM python:3.12-slim` and that `database/connection.py`, `plugins/commands.py` and `bot.py` are at those exact paths in the repository. Keep the same database, collection and bot credentials. Deploy once. Request fresh links for pending verifications.

If the logs show `No module named 'database.connection'`, check the branch, deployed commit and Render Root Directory. A cache reset cannot supply missing files. The Docker build checks the required files and imports the bot and plugins with dummy settings before deployment.

1. Telegram opens a private verification page with a random code. Preview requests do not create a short link. The destination is absent from the page and its source.
2. After the browser checks, tap **Continue to shortener** once. The server requests the short link, records the browser session, and redirects with HTTP 303. Use one HTTPS hostname for the entire verification flow. Cookies must be enabled.
3. Complete the provider steps in that same browser. The provider receives a random return URL on your service. A different browser, an expired ticket, or a repeated return cannot unlock the Telegram link. An early return can be retried after the minimum delay. The final Telegram token is single-use and tied to the original user and file.
4. If the site opens in a different browser, request a new link and start in Chrome. If the provider API fails, check the configured credentials, domain and return URL policy. The provider must accept HTTPS destinations on your Render domain and return a short HTTPS URL in text or the JSON field `shortenedUrl`.

The browser shows the real provider address after navigation. Cookies and elapsed time limit sharing and instant returns. Neither proves the provider steps were completed. For that guarantee the provider must supply a verifiable, per-visit server notification or completion API. This version uses the existing link creation API only.

## Behavior after updating

- Old verification links expire on upgrade. Request the file again. New links are single-use, bound to the requesting account and file, and stored in `verification_links`. Previously verified time windows still apply.
- The automatic midnight restart was removed. Manual `/restart` remains available. New scheduled file deletions are stored in `file_deletions` and retried when the service returns. Telegram permissions and message age can prevent deletion. Old in-memory timers cannot be recovered.
- Search buttons and unsent batches live in memory. During a restart these may expire or need to be requested again. Indexing channels and saved files stay in MongoDB.
- Telegram rejecting a poster now produces a text post. Clicking an expired search page gives a prompt to search again. Repeated successful health checks no longer fill Logs.
- The attached log ended with a graceful SIGTERM on 2027-01-01 at 00:05:17 UTC. Check Render Events at that time for the reason. The log alone does not establish a crash, memory limit or quota issue.

## Free plan limits

[Render Free services](https://render.com/docs/free) can sleep after 15 minutes without inbound traffic. A request to the public service URL wakes the service and may take about a minute. Pyrofork uses an outbound Telegram connection. A Telegram message alone cannot reliably wake a sleeping web service. A self-check cannot wake an already stopped service or guarantee uninterrupted operation. Free workspaces share 750 instance hours per calendar month. A single continuously running service uses 744 hours in a 31-day month.

## Local checks

Use Python 3.12 in a fresh virtual environment from the project root.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

For the MongoDB integration test, run a disposable MongoDB 8 server locally and set `TEST_MONGO_PORT` to its loopback port. The test uses and removes a separate randomly named test database. All Telegram calls use test doubles. No production bot credentials are needed.
