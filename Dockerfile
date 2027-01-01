FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install -r requirements.txt && python -m pip check
RUN useradd --system --create-home bot && chown bot:bot /app
COPY --chown=bot:bot bot.py Script.py info.py logging.conf scheduled_deletes.py telegram_media.py utils.py verification.py verify.html ./

# GitHub file uploads can flatten both packages while leaving older folders
# in the repo. Select one complete layout so old and new modules never mix.
RUN --mount=type=bind,target=/src set -eu; \
    if [ -s /src/database/connection.py ]; then \
        echo "Using database/ and plugins/ from the repository"; \
        cp -R /src/database /src/plugins /app/; \
    elif [ -s /src/connection.py ]; then \
        echo "Restoring database/ and plugins/ from root files"; \
        mkdir database plugins; \
        touch database/__init__.py plugins/__init__.py; \
        for name in channel_db connection ia_filterdb users_chats_db; do \
            cp "/src/$name.py" database/; \
        done; \
        for name in admin_commands autopost banned broadcast commands db_cleaner \
            db_listener deletefiles fsub_manager group_manager index index_channels \
            join_request menu movies_series new_alert pm_filter premium setphoto \
            settings_cb status system_cmds welcome; do \
            cp "/src/$name.py" plugins/; \
        done; \
    else \
        echo "Missing database/connection.py and root connection.py" >&2; exit 1; \
    fi; \
    chown -R bot:bot database plugins
USER bot
# Catch incomplete uploads before Render attempts to start the bot.
RUN for file in database/connection.py plugins/commands.py scheduled_deletes.py telegram_media.py verification.py verify.html; do \
        test -s "$file" || { echo "Missing $file. Upload the full project at the repository root." >&2; exit 1; }; \
    done && \
    API_ID=12345 API_HASH=test BOT_TOKEN=12345:dummy ADMINS=123 LOG_CHANNEL=-100123 DATABASE_URI=mongodb://127.0.0.1:27017 \
    python -c "import bot, importlib, pkgutil, plugins; [importlib.import_module(m.name) for m in pkgutil.iter_modules(plugins.__path__, 'plugins.')]"
EXPOSE 10000
CMD ["python", "bot.py"]
