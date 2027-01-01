FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install -r requirements.txt && python -m pip check
RUN useradd --system --create-home bot && chown bot:bot /app
COPY --chown=bot:bot . .
USER bot
# Catch incomplete uploads before Render attempts to start the bot.
RUN for file in database/connection.py plugins/commands.py scheduled_deletes.py telegram_media.py verification.py verify.html; do \
        test -s "$file" || { echo "Missing $file. Upload the full project at the repository root." >&2; exit 1; }; \
    done && \
    API_ID=12345 API_HASH=test BOT_TOKEN=12345:dummy ADMINS=123 LOG_CHANNEL=-100123 DATABASE_URI=mongodb://127.0.0.1:27017 \
    python -c "import bot, importlib, pkgutil, plugins; [importlib.import_module(m.name) for m in pkgutil.iter_modules(plugins.__path__, 'plugins.')]"
EXPOSE 10000
CMD ["python", "bot.py"]
