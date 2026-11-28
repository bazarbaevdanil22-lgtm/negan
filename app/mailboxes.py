"""Read-only IMAP ingestion for a user's support inboxes."""

import asyncio
import hashlib
import imaplib
import logging
import os
import re
import ssl
import time
from contextlib import contextmanager, suppress
from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime
from html.parser import HTMLParser
from typing import Annotated

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr

from . import analysis_profile, auth, db
from .storage_keys import storage_cipher

router = APIRouter(prefix="/api/mailboxes", tags=["Email"])
CurrentUser = Annotated[int, Depends(auth.require_login)]
HOSTS = {"imap.gmail.com", "imap.yandex.com", "imap.yandex.ru", "imap.ya.ru", "imap.mail.ru"}
MAX_BYTES = 1024 * 1024
INTERVAL = 300
BATCH_SIZE = 10
logger = logging.getLogger(__name__)


class ConnectionSettings(BaseModel):
    address: str = Field(max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    host: str = Field(max_length=253)
    port: int = 993
    password: SecretStr
    automatic: bool = True


class AutomaticSettings(BaseModel):
    automatic: bool


def initialize():
    with db.connect() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS mailboxes (
                id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES auth_users(id),
                address TEXT NOT NULL, host TEXT NOT NULL, port INTEGER NOT NULL,
                secret BLOB, automatic INTEGER NOT NULL, next_sync REAL NOT NULL,
                lease_until REAL NOT NULL DEFAULT 0, uidvalidity INTEGER,
                last_uid INTEGER NOT NULL DEFAULT 0, last_sync TEXT, error TEXT,
                UNIQUE(user_id, address, host, port)
            );
            CREATE INDEX IF NOT EXISTS mailboxes_due ON mailboxes(next_sync) WHERE secret IS NOT NULL;
            CREATE TABLE IF NOT EXISTS mailbox_receipts (
                mailbox_id INTEGER NOT NULL REFERENCES mailboxes(id),
                digest TEXT NOT NULL, PRIMARY KEY(mailbox_id, digest)
            );
        """)


def cipher():
    return storage_cipher(os.getenv("SUPPORT_EMAIL_KEY"), b"email")


@contextmanager
def inbox(host, port, address, password):
    client = imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context(), timeout=8)
    try:
        client.login(address, password)
        if client.select("INBOX", readonly=True)[0] != "OK":
            raise imaplib.IMAP4.error("Inbox unavailable")
        yield client
    finally:
        with suppress(OSError, imaplib.IMAP4.error):
            client.logout()


def permitted_host(host):
    extra = {value.strip().lower() for value in os.getenv("SUPPORT_IMAP_HOSTS", "").split(",")}
    return bool(host and host in HOSTS | extra)


@router.get("")
def list_mailboxes(user_id: CurrentUser):
    now = time.time()
    with db.connect() as connection:
        return [dict(row) for row in connection.execute("""
            SELECT id, address, host, port, automatic, last_sync, error,
                   (lease_until > ? OR next_sync = 0) AS pending
            FROM mailboxes WHERE user_id = ? AND secret IS NOT NULL ORDER BY id
        """, (now, user_id))]


@router.post("", status_code=201)
def connect(settings: ConnectionSettings, user_id: CurrentUser):
    host = settings.host.strip().lower()
    address = settings.address.strip()
    password = settings.password.get_secret_value()
    if not permitted_host(host) or settings.port != 993:
        raise HTTPException(422, "Выберите разрешённый IMAP-сервер и порт 993.")
    if not address.isascii() or not 1 <= len(password) <= 512 or any(not 32 <= ord(c) <= 126 for c in password):
        raise HTTPException(422, "Проверьте адрес почты и пароль приложения.")
    try:
        secret = cipher().encrypt(password.encode())
    except ValueError:
        raise HTTPException(503, "На сервере не настроено шифрование почтовых паролей.") from None
    try:
        with inbox(host, settings.port, address, password):
            pass
    except imaplib.IMAP4.error:
        raise HTTPException(422, "IMAP отклонил вход. Проверьте пароль приложения и доступ к IMAP.") from None
    except OSError:
        raise HTTPException(502, "Не удалось подключиться к IMAP-серверу.") from None
    with db.connect() as connection:
        connection.execute("""
            INSERT INTO mailboxes (user_id, address, host, port, secret, automatic, next_sync)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(user_id, address, host, port) DO UPDATE SET
                secret = excluded.secret, automatic = excluded.automatic,
                error = NULL, lease_until = 0, next_sync = 0
        """, (user_id, address.lower(), host, settings.port, secret, settings.automatic))
    return {"queued": True}


def update_owned(statement, values, mailbox_id, user_id):
    with db.connect() as connection:
        changed = connection.execute(
            "UPDATE mailboxes SET " + statement + " WHERE id = ? AND user_id = ? AND secret IS NOT NULL",
            (*values, mailbox_id, user_id),
        ).rowcount
    if not changed:
        raise HTTPException(404, "Почтовый ящик не найден.")


@router.post("/{mailbox_id}/sync", status_code=202)
def request_sync(mailbox_id: int, user_id: CurrentUser):
    update_owned("next_sync = 0", (), mailbox_id, user_id)
    return {"queued": True}


@router.patch("/{mailbox_id}")
def set_automatic(mailbox_id: int, settings: AutomaticSettings, user_id: CurrentUser):
    update_owned("automatic = ?", (settings.automatic,), mailbox_id, user_id)
    return {"automatic": settings.automatic}


@router.delete("/{mailbox_id}", status_code=204)
def disconnect(mailbox_id: int, user_id: CurrentUser):
    update_owned("secret = NULL, automatic = 0, lease_until = 0", (), mailbox_id, user_id)


class PlainHTML(HTMLParser):
    hidden = {"script", "style", "blockquote", "head"}
    blocks = {"p", "div", "br", "li", "tr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skipped = []

    def handle_starttag(self, tag, attrs):
        if tag in self.hidden:
            self.skipped.append(tag)
        elif not self.skipped and tag in self.blocks:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.skipped and self.skipped[-1] == tag:
            self.skipped.pop()
        elif not self.skipped and tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skipped:
            self.parts.append(data)


SIGNATURE = re.compile(
    r"(?im)^\s*(?:--[ \t]*$|sent from my .+$|отправлено с .+$|on .+ wrote:\s*$|"
    r"[- ]*original message[- ]*$|[- ]*исходное сообщение[- ]*$)"
)


def parse_message(raw):
    message = BytesParser(policy=policy.default).parsebytes(raw)
    subject = " ".join(str(message.get("Subject", "")).split())[:300]
    name, sender = parseaddr(str(message.get("From", "")))
    body = message.get_body(preferencelist=("plain", "html"))
    text = ""
    if body:
        charset = body.get_content_charset() or "utf-8"
        payload = body.get_payload(decode=True) or b""
        try:
            text = payload.decode(charset, errors="replace")
        except (LookupError, UnicodeError):
            text = payload.decode("utf-8", errors="replace")
        if body.get_content_subtype() == "html":
            parser = PlainHTML()
            parser.feed(text)
            parser.close()
            text = "".join(parser.parts)
    text = SIGNATURE.split(text.replace("\r\n", "\n").replace("\r", "\n"), maxsplit=1)[0]
    text = re.sub(r"(?m)^\s*>[^\n]*", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()[:10000]
    try:
        date = parsedate_to_datetime(str(message.get("Date", "")))
        date = date.replace(tzinfo=db.LOCAL_TZ) if date.tzinfo is None else date
        date = date.astimezone(db.LOCAL_TZ)
    except (ValueError, TypeError, OverflowError):
        date = datetime.now(db.LOCAL_TZ)
    return dict(text=text or subject, email_subject=subject, email_sender=sender[:254],
                customer=(name or sender)[:120], channel="Email",
                email_message_id=str(message.get("Message-ID", ""))[:254]), date.isoformat()


def imap_result(result):
    status, data = result
    if status != "OK":
        raise imaplib.IMAP4.error("IMAP operation failed")
    return data


def mailbox_snapshot(client, mailbox):
    epoch = int(client.response("UIDVALIDITY")[1][0])
    end = int(client.response("UIDNEXT")[1][0]) - 1
    same_epoch = epoch == mailbox["uidvalidity"]
    cursor = mailbox["last_uid"] if same_epoch else max(0, end - 500)
    if cursor >= end:
        return epoch, end, [], False
    window = min(end, cursor + 500)
    values = imap_result(client.uid("SEARCH", None, "UID", f"{cursor + 1}:{window}"))
    uids = sorted(int(uid) for uid in (values[0] or b"").split())
    if not same_epoch:
        uids = uids[-50:]
    return epoch, window, uids[:BATCH_SIZE], len(uids) > BATCH_SIZE or window < end


def read_message(client, uid):
    size_data = imap_result(client.uid("FETCH", str(uid), "(RFC822.SIZE)"))
    if not size_data or size_data == [None]:
        return None
    size = re.search(rb"RFC822\.SIZE (\d+)", size_data[0] or b"")
    if size is None:
        raise imaplib.IMAP4.error("IMAP message size missing")
    if int(size.group(1)) > MAX_BYTES:
        return None
    data = imap_result(client.uid("FETCH", str(uid), f"(BODY.PEEK[]<0.{MAX_BYTES + 1}>)"))
    for part in data:
        if isinstance(part, tuple) and len(part[1]) <= MAX_BYTES:
            return part[1]
    return None


def claim():
    now = time.time()
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("""
            SELECT * FROM mailboxes WHERE secret IS NOT NULL AND next_sync <= ? AND lease_until <= ?
                AND (automatic = 1 OR next_sync = 0) ORDER BY next_sync, id LIMIT 1
        """, (now, now)).fetchone()
        if row:
            mailbox = dict(row)
            mailbox["lease_until"] = now + 900
            connection.execute("UPDATE mailboxes SET lease_until = ?, next_sync = ? WHERE id = ?",
                               (mailbox["lease_until"], now + INTERVAL, mailbox["id"]))
            return mailbox
    return None


def save_progress(mailbox, epoch, uid, digest=None, appeal=None, analysis=None, date=None):
    with db.connect() as connection:
        changed = connection.execute("""
            UPDATE mailboxes SET uidvalidity = ?, last_uid = ? WHERE id = ? AND lease_until = ?
        """, (epoch, uid, mailbox["id"], mailbox["lease_until"])).rowcount
        if changed and digest:
            receipt = connection.execute("INSERT OR IGNORE INTO mailbox_receipts VALUES (?, ?)",
                                         (mailbox["id"], digest)).rowcount
            if receipt:
                db.insert(connection, {**appeal, "mailbox_id": mailbox["id"]},
                          analysis, date, user_id=mailbox["user_id"])
    return bool(changed)


def synchronize(mailbox):
    if not permitted_host(mailbox["host"]) or mailbox["port"] != 993:
        raise ValueError("IMAP server disabled")
    password = cipher().decrypt(mailbox["secret"]).decode()
    analyzer = analysis_profile.analyzer_for(mailbox["user_id"])
    with inbox(mailbox["host"], mailbox["port"], mailbox["address"], password) as client:
        epoch, end, uids, more = mailbox_snapshot(client, mailbox)
        for uid in uids:
            raw = read_message(client, uid)
            if raw:
                appeal, date = parse_message(raw)
                if appeal["text"]:
                    text = "\n\n".join(filter(None, (appeal["email_subject"], appeal["text"])))[:10000]
                    result = analyzer.analyze(text)
                    if not save_progress(mailbox, epoch, uid, hashlib.sha256(raw).hexdigest(), appeal, result, date):
                        return False
                    continue
            if not save_progress(mailbox, epoch, uid):
                return False
        if len(uids) < BATCH_SIZE or not more:
            save_progress(mailbox, epoch, end)
    return more


def process_one():
    mailbox = claim()
    if mailbox is None:
        return False
    error = None
    more = False
    try:
        more = synchronize(mailbox)
    except (OSError, imaplib.IMAP4.error, ValueError, InvalidToken):
        error = "Синхронизация не удалась. Проверьте доступ к IMAP и пароль приложения."
    except Exception:
        logger.error("Email synchronization failed for mailbox %s", mailbox["id"])
        error = "Не удалось обработать входящие письма."
    with db.connect() as connection:
        connection.execute("""
            UPDATE mailboxes SET lease_until = 0, error = ?,
                last_sync = coalesce(?, last_sync),
                next_sync = CASE WHEN next_sync = 0 OR ? THEN 0 ELSE ? END
            WHERE id = ? AND lease_until = ?
        """, (error, None if error else datetime.now(db.LOCAL_TZ).isoformat(), more,
              time.time() + INTERVAL, mailbox["id"], mailbox["lease_until"]))
    return True


async def worker(stopping: asyncio.Event):
    while not stopping.is_set():
        try:
            if await asyncio.to_thread(process_one):
                await asyncio.sleep(0)
                continue
        except Exception:
            logger.error("Email synchronization worker could not reach storage")
        with suppress(TimeoutError):
            await asyncio.wait_for(stopping.wait(), timeout=8)
