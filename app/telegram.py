import hmac
import logging
import os
import re
import secrets
from datetime import datetime
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from pydantic import BaseModel, Field, SecretStr, model_validator

from . import analysis_profile, auth, db
from .storage_keys import storage_cipher
from .telegram_analysis import analyze as analyze_locally

bots_router = APIRouter(prefix="/api/bots", tags=["Telegram"])
webhook_router = APIRouter(prefix="/api/webhook/telegram")
CurrentUser = Annotated[int, Depends(auth.require_login)]
TOKEN_PATTERN = re.compile(r"[0-9]{1,20}:[A-Za-z0-9_-]{20,100}")
GREETING = "Здравствуйте! Опишите ваш вопрос или проблему, и мы передадим её в службу поддержки"

# HTTPX logs request URLs at INFO, while the Telegram Bot API puts credentials in its URLs.
logging.getLogger("httpx").setLevel(logging.WARNING)


class ConnectBot(BaseModel):
    bot_token: SecretStr


class DisconnectBot(BaseModel):
    bot_id: int = Field(gt=0)


class BotSummary(BaseModel):
    id: int
    bot_username: str
    is_active: bool
    ticket_count: int


class TelegramChat(BaseModel):
    id: int


class TelegramSender(BaseModel):
    first_name: str = ""
    last_name: str = ""
    username: str = ""
    is_bot: bool = False


class TelegramMessageReference(BaseModel):
    message_id: int


class TelegramMessage(BaseModel):
    message_id: int | None = None
    reply_to_message: TelegramMessageReference | None = None
    chat: TelegramChat
    date: int = Field(ge=0, le=253402214399)
    text: str | None = Field(default=None, max_length=10000)
    sender: TelegramSender | None = Field(default=None, alias="from")


class TelegramUpdate(BaseModel):
    update_id: int = Field(ge=0, le=2**63 - 1)
    message: TelegramMessage | None = None


def initialize():
    with db.connect() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS telegram_bots (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES auth_users(id),
                telegram_id INTEGER NOT NULL UNIQUE,
                bot_token BLOB,
                bot_username TEXT NOT NULL,
                is_active INTEGER NOT NULL CHECK(is_active IN (0, 1)),
                webhook_id TEXT NOT NULL UNIQUE,
                webhook_secret_hash TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS telegram_bots_owner ON telegram_bots(user_id);
            CREATE TABLE IF NOT EXISTS telegram_updates (
                bot_id INTEGER NOT NULL REFERENCES telegram_bots(id),
                update_id INTEGER NOT NULL,
                PRIMARY KEY (bot_id, update_id)
            );
        """)


def cipher() -> Fernet:
    try:
        return storage_cipher(os.getenv("SUPPORT_TELEGRAM_KEY"), b"telegram")
    except ValueError:
        raise HTTPException(503, "На сервере требуется настроить ключ шифрования Telegram.") from None


def public_origin() -> str:
    url = (os.getenv("SUPPORT_TELEGRAM_WEBHOOK_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
            or parts.path or parts.query or parts.fragment):
        raise HTTPException(503, "На сервере требуется настроить публичный HTTPS-адрес для вебхука Telegram.")
    return url


def telegram_api(token: str, method: str, data: dict | None = None):
    operation = {"getMe": "проверку токена", "setWebhook": "установку вебхука",
                 "deleteWebhook": "отключение вебхука", "sendMessage": "отправку сообщения"}[method]
    try:
        response = httpx.post(f"https://api.telegram.org/bot{token}/{method}", json=data or {},
                              timeout=httpx.Timeout(10, connect=5))
    except httpx.TimeoutException:
        raise HTTPException(504, f"Telegram не ответил вовремя на {operation}. Попробуйте ещё раз.") from None
    except httpx.HTTPError:
        raise HTTPException(502, f"Сервер не смог связаться с Telegram для операции «{operation}».") from None

    if response.status_code in {401, 404} or (method == "getMe" and response.status_code == 400):
        raise HTTPException(422, "Telegram не принял токен бота. Проверьте токен в @BotFather.")
    try:
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError
        if response.is_success and payload.get("ok") is True and payload.get("result") is not None:
            return payload["result"]
        description = str(payload.get("description", "")).casefold()
        if method == "setWebhook" and "bad webhook" in description:
            raise HTTPException(502, "Telegram отклонил HTTPS-адрес вебхука. Проверьте публичный туннель.")
    except ValueError:
        pass
    raise HTTPException(502, f"Telegram отклонил запрос на {operation} (HTTP {response.status_code}).")


def send_message(encrypted_token: bytes, chat_id: int, text: str) -> int:
    try:
        token = cipher().decrypt(encrypted_token).decode()
    except InvalidToken:
        raise HTTPException(503, "Не удалось расшифровать токен бота.") from None
    result = telegram_api(token, "sendMessage", {"chat_id": chat_id, "text": text})
    if not isinstance(result, dict) or type(result.get("message_id")) is not int:
        raise HTTPException(502, "Telegram не вернул подтверждение отправки.")
    return result["message_id"]


class AlertSettings(BaseModel):
    chat_id: int | None = Field(default=None, gt=0, le=2**52 - 1)
    enabled: bool = False

    @model_validator(mode="after")
    def require_chat_id(self):
        if self.enabled and self.chat_id is None:
            raise ValueError("Для уведомлений укажите Telegram Chat ID.")
        return self


def get_settings(connection, user_id):
    row = connection.execute("SELECT chat_id, enabled FROM telegram_alert_settings WHERE user_id = ?",
                             (user_id,)).fetchone()
    return AlertSettings(**row) if row else AlertSettings()


@bots_router.get("/alerts", response_model=AlertSettings)
def alert_settings(user_id: CurrentUser):
    with db.connect() as connection:
        return get_settings(connection, user_id)


@bots_router.put("/alerts", response_model=AlertSettings)
def save_alert_settings(body: AlertSettings, user_id: CurrentUser):
    with db.connect() as connection:
        connection.execute("""
            INSERT INTO telegram_alert_settings (user_id, chat_id, enabled) VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET chat_id = excluded.chat_id, enabled = excluded.enabled
        """, (user_id, body.chat_id, body.enabled))
    return body


@bots_router.post("/alerts/test", status_code=204)
def test_alert(user_id: CurrentUser):
    with db.connect() as connection:
        settings = get_settings(connection, user_id)
        bot = connection.execute("""
            SELECT bot_token FROM telegram_bots WHERE user_id = ? AND is_active = 1 ORDER BY id LIMIT 1
        """, (user_id,)).fetchone()
    if settings.chat_id is None:
        raise HTTPException(409, "Сначала сохраните Telegram Chat ID.")
    if bot is None:
        raise HTTPException(409, "Сначала подключите Telegram-бота.")
    send_message(bot["bot_token"], settings.chat_id, "🔔 Тестовое уведомление от «Контур • Аналитика поддержки».")


def send_critical_alert(bot_id: int, user_id: int, name: str, category: str, text: str):
    with db.connect() as connection:
        settings = get_settings(connection, user_id)
        bot = connection.execute("""
            SELECT bot_token FROM telegram_bots WHERE id = ? AND user_id = ? AND is_active = 1
        """, (bot_id, user_id)).fetchone()
    if not settings.enabled or not bot:
        return
    prefix = f"⚠️ Критическое обращение! Клиент: {name or 'Без имени'} | Категория: {category} | Текст: "
    # Count UTF-16 units conservatively for Telegram's message limit.
    content = (prefix + text).encode("utf-16-le")[:4096 * 2].decode("utf-16-le", errors="ignore")
    try:
        send_message(bot["bot_token"], settings.chat_id, content)
    except HTTPException as error:
        logging.getLogger(__name__).warning("Telegram alert failed for bot id=%s (HTTP %s)", bot_id, error.status_code)


def followup_ticket(connection, bot, message):
    params = (bot["id"], bot["user_id"], message.chat.id)
    if message.reply_to_message:
        return connection.execute("""
            SELECT a.id FROM appeals a JOIN ticket_messages m ON m.ticket_id = a.id
            WHERE a.bot_id = ? AND a.user_id = ? AND a.client_chat_id = ?
              AND m.direction = 'outgoing' AND m.telegram_message_id = ?
        """, (*params, message.reply_to_message.message_id)).fetchone()
    return connection.execute("""
        SELECT a.id FROM appeals a
        WHERE a.bot_id = ? AND a.user_id = ? AND a.client_chat_id = ? AND a.status = 'В работе'
          AND EXISTS (SELECT 1 FROM ticket_messages m WHERE m.ticket_id = a.id AND m.direction = 'outgoing')
        ORDER BY (SELECT MAX(m.id) FROM ticket_messages m WHERE m.ticket_id = a.id) DESC LIMIT 1
    """, params).fetchone()


@bots_router.get("", response_model=list[BotSummary])
def list_bots(user_id: CurrentUser):
    with db.connect() as connection:
        return [dict(row) for row in connection.execute("""
            SELECT b.id, b.bot_username, b.is_active, COUNT(a.id) AS ticket_count
            FROM telegram_bots b
            LEFT JOIN appeals a ON a.bot_id = b.id AND a.user_id = b.user_id
            WHERE b.user_id = ?
            GROUP BY b.id ORDER BY b.is_active DESC, b.id DESC
        """, (user_id,))]


@bots_router.post("/connect", response_model=BotSummary)
def connect_bot(body: ConnectBot, user_id: CurrentUser):
    token = body.bot_token.get_secret_value().strip()
    if not TOKEN_PATTERN.fullmatch(token):
        raise HTTPException(422, "Введите API-токен от @BotFather.")
    origin = public_origin()
    encryption = cipher()
    profile = telegram_api(token, "getMe")
    if (not isinstance(profile, dict) or profile.get("is_bot") is not True
            or type(profile.get("id")) is not int or not isinstance(profile.get("username"), str)
            or not profile["username"]):
        raise HTTPException(502, "Telegram не вернул профиль бота.")

    username = profile["username"]
    webhook_id, webhook_secret = (secrets.token_urlsafe(32) for _ in range(2))
    with db.connect() as connection:
        # Serialize connect/disconnect so a second operation cannot overwrite a webhook mid-transition.
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute("SELECT id, user_id FROM telegram_bots WHERE telegram_id = ?",
                                      (profile["id"],)).fetchone()
        if existing is not None and existing["user_id"] != user_id:
            raise HTTPException(409, "Этот бот уже связан с другим аккаунтом.")
        bot_id = connection.execute("""
            INSERT INTO telegram_bots
            (user_id, telegram_id, bot_token, bot_username, is_active, webhook_id, webhook_secret_hash)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                bot_token = excluded.bot_token, bot_username = excluded.bot_username, is_active = 1,
                webhook_id = excluded.webhook_id, webhook_secret_hash = excluded.webhook_secret_hash
            RETURNING id
        """, (user_id, profile["id"], encryption.encrypt(token.encode()), username, webhook_id,
              auth.token_hash(webhook_secret))).fetchone()["id"]
        if telegram_api(token, "setWebhook", {
            "url": f"{origin}/api/webhook/telegram/{webhook_id}",
            "secret_token": webhook_secret,
            "allowed_updates": ["message"],
        }) is not True:
            raise HTTPException(502, "Telegram не подтвердил установку вебхука.")
        count = connection.execute("SELECT COUNT(*) FROM appeals WHERE bot_id = ? AND user_id = ?",
                                   (bot_id, user_id)).fetchone()[0]
    return BotSummary(id=bot_id, bot_username=username, is_active=True, ticket_count=count)


@bots_router.post("/disconnect", status_code=204)
def disconnect_bot(body: DisconnectBot, user_id: CurrentUser):
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        bot = connection.execute("""
            SELECT bot_token, is_active FROM telegram_bots WHERE id = ? AND user_id = ?
        """, (body.bot_id, user_id)).fetchone()
        if bot is None:
            raise HTTPException(404, "Бот не найден.")
        if bot["is_active"]:
            try:
                token = cipher().decrypt(bot["bot_token"]).decode()
            except InvalidToken:
                raise HTTPException(503, "Не удалось расшифровать токен бота.") from None
            if telegram_api(token, "deleteWebhook") is not True:
                raise HTTPException(502, "Telegram не подтвердил отключение вебхука.")
            connection.execute("UPDATE telegram_bots SET is_active = 0, bot_token = NULL WHERE id = ?",
                               (body.bot_id,))


def authenticated_bot(connection, webhook_id: str, secret: str | None):
    bot = connection.execute("""
        SELECT * FROM telegram_bots WHERE webhook_id = ? AND is_active = 1
    """, (webhook_id,)).fetchone()
    if bot is None or not secret or not hmac.compare_digest(
            bot["webhook_secret_hash"], auth.token_hash(secret)):
        raise HTTPException(404, "Вебхук не найден.")
    return bot


@webhook_router.post("/{webhook_id}", include_in_schema=False)
def receive_update(webhook_id: str, update: TelegramUpdate, background_tasks: BackgroundTasks,
                   secret: Annotated[str | None, Header(alias="X-Telegram-Bot-Api-Secret-Token")] = None):
    message = update.message
    text = (message.text or "").strip() if message else ""
    with db.connect() as connection:
        bot = authenticated_bot(connection, webhook_id, secret)
        if not text or (message.sender and message.sender.is_bot):
            return {"ok": True}
        if connection.execute("SELECT 1 FROM telegram_updates WHERE bot_id = ? AND update_id = ?",
                              (bot["id"], update.update_id)).fetchone():
            return {"ok": True}

    command = text.split(maxsplit=1)[0].casefold()
    is_start = command in {"/start", "/start@" + bot["bot_username"].casefold()}
    if not is_start:
        analyzer = analysis_profile.analyzer_for(bot["user_id"])
        analysis = analyzer.analyze(text, fallback=analyze_locally)

    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        bot = authenticated_bot(connection, webhook_id, secret)
        inserted = connection.execute("""
            INSERT INTO telegram_updates VALUES (?, ?) ON CONFLICT(bot_id, update_id) DO NOTHING
        """, (bot["id"], update.update_id)).rowcount
        if not inserted:
            return {"ok": True}

        if is_start:
            # Telegram executes Bot API methods embedded in the webhook response.
            return {"method": "sendMessage", "chat_id": message.chat.id, "text": GREETING}

        sender = message.sender
        name = (" ".join(filter(None, (sender.first_name, sender.last_name))).strip()
                or sender.username) if sender else ""
        created_at = datetime.fromtimestamp(message.date, db.LOCAL_TZ).isoformat()
        followup = followup_ticket(connection, bot, message)
        if followup:
            connection.execute("""
                INSERT INTO ticket_messages (ticket_id, direction, text, created_at, telegram_message_id)
                VALUES (?, 'incoming', ?, ?, ?)
            """, (followup["id"], text, created_at, message.message_id))
            connection.execute("""
                UPDATE appeals SET
                    priority = CASE WHEN ? = 'Критический' THEN 'Критический' ELSE priority END,
                    status = CASE WHEN status = 'Решено' THEN 'В работе' ELSE status END
                WHERE id = ?
            """, (analysis.priority, followup["id"]))
        else:
            db.insert(connection, {"text": text, "channel": "Telegram", "customer": name[:120]},
                      analysis, created_at, user_id=bot["user_id"], bot_id=bot["id"],
                      client_chat_id=message.chat.id)
        if analysis.priority == "Критический" or analysis.emotion == "Гнев":
            background_tasks.add_task(send_critical_alert, bot["id"], bot["user_id"],
                                      name[:120], analysis.category, text)
    return {"ok": True}
