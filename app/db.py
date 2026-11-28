import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .demo import DEMO
from .models import Appeal
from .nlp import local_analysis

DB_PATH = Path(os.getenv("SUPPORT_DB", Path(__file__).resolve().parent.parent / "appeals.sqlite3"))
LOCAL_TZ = timezone(timedelta(hours=5))


@contextmanager
def connect():
    connection = sqlite3.connect(DB_PATH, timeout=12)
    connection.execute("PRAGMA foreign_keys=ON")
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def insert(connection, appeal, analysis, created_at, demo=False, *,
           user_id=None, bot_id=None, client_chat_id=None):
    payload = analysis.model_dump(exclude={"emotion", "category", "priority", "complaint", "sentiment"})
    cursor = connection.execute("""
        INSERT INTO appeals (text, channel, customer, created_at, demo, emotion, category,
                             priority, complaint, sentiment, analysis, user_id, bot_id, client_chat_id,
                             email_subject, email_sender, mailbox_id, email_message_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (appeal["text"], appeal["channel"], appeal["customer"], created_at, demo,
          analysis.emotion, analysis.category, analysis.priority, analysis.complaint, analysis.sentiment,
          json.dumps(payload, ensure_ascii=False), user_id, bot_id, client_chat_id,
          appeal.get("email_subject"), appeal.get("email_sender"), appeal.get("mailbox_id"),
          appeal.get("email_message_id")))
    return Appeal(
        **appeal, **analysis.model_dump(), id=cursor.lastrowid, created_at=created_at, demo=demo,
    )


def initialize():
    with connect() as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS appeals (
                id INTEGER PRIMARY KEY, text TEXT NOT NULL, channel TEXT NOT NULL, customer TEXT NOT NULL,
                created_at TEXT NOT NULL, demo INTEGER NOT NULL, emotion TEXT NOT NULL, category TEXT NOT NULL,
                priority TEXT NOT NULL, complaint INTEGER NOT NULL, sentiment TEXT NOT NULL, analysis TEXT NOT NULL
            )
        """)
        columns = {column["name"] for column in connection.execute("PRAGMA table_info(appeals)")}
        for column, definition in (
            ("user_id", "INTEGER REFERENCES auth_users(id)"),
            ("bot_id", "INTEGER REFERENCES telegram_bots(id)"),
            ("client_chat_id", "INTEGER"),
            ("email_subject", "TEXT"),
            ("email_sender", "TEXT"),
            ("mailbox_id", "INTEGER"),
            ("email_message_id", "TEXT"),
            ("status", "TEXT NOT NULL DEFAULT 'Новое' CHECK(status IN ('Новое','В работе','Решено'))"),
        ):
            if column not in columns:
                connection.execute(f"ALTER TABLE appeals ADD COLUMN {column} {definition}")
        connection.execute("""
            CREATE INDEX IF NOT EXISTS appeals_telegram_owner
            ON appeals(user_id, created_at DESC, id DESC) WHERE bot_id IS NOT NULL
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS appeals_telegram_bot
            ON appeals(bot_id, user_id) WHERE bot_id IS NOT NULL
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS appeals_email_owner
            ON appeals(user_id, created_at DESC, id DESC) WHERE email_subject IS NOT NULL
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS ticket_messages (
                id INTEGER PRIMARY KEY,
                ticket_id INTEGER NOT NULL REFERENCES appeals(id),
                direction TEXT NOT NULL CHECK(direction IN ('incoming', 'outgoing')),
                text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                telegram_message_id INTEGER,
                request_id TEXT UNIQUE
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS ticket_messages_ticket ON ticket_messages(ticket_id, id)")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS telegram_alert_settings (
                user_id INTEGER PRIMARY KEY REFERENCES auth_users(id),
                chat_id INTEGER,
                enabled INTEGER NOT NULL CHECK(enabled IN (0, 1))
            )
        """)
        connection.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY)")
        seed = connection.execute("INSERT OR IGNORE INTO metadata VALUES ('demo_initialized')").rowcount
        if seed and os.getenv("SUPPORT_DEMO", "1") != "0":
            now = datetime.now(LOCAL_TZ)
            for days, channel, customer, text in DEMO:
                insert(connection, dict(text=text, channel=channel, customer=customer), local_analysis(text),
                       (now - timedelta(days=days)).isoformat(), demo=True)


def as_appeal(row):
    data = dict(row)
    data.update(json.loads(data.pop("analysis")))
    return Appeal.model_validate(data)


SOURCE_CONDITIONS = {
    None: "(bot_id IS NOT NULL OR email_subject IS NOT NULL)",
    "email": "email_subject IS NOT NULL",
    "telegram": "bot_id IS NOT NULL",
}


def select(user_id, filters, *, limit=None, offset=0):
    conditions = ["user_id = ?", SOURCE_CONDITIONS[filters.source]]
    values = [user_id]
    for field in ("emotion", "category", "priority", "channel", "status"):
        if value := getattr(filters, field):
            conditions.append(f"{field} = ?")
            values.append(value)
    if filters.unresolved:
        conditions.append("status != 'Решено'")
    if query := filters.q.strip().casefold():
        conditions.append("(instr(casefold(text), ?) > 0 OR instr(casefold(coalesce(email_subject, '')), ?) > 0)")
        values.extend((query, query))
    where = " WHERE " + " AND ".join(conditions)
    with connect() as connection:
        connection.create_function("casefold", 1, str.casefold)
        if limit is None:
            return [as_appeal(row) for row in connection.execute(
                "SELECT * FROM appeals" + where + " ORDER BY created_at DESC, id DESC", values)]
        connection.execute("BEGIN")
        total = connection.execute("SELECT COUNT(*) FROM appeals" + where, values).fetchone()[0]
        rows = connection.execute(
            "SELECT * FROM appeals" + where + " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            [*values, limit, offset])
        return [as_appeal(row) for row in rows], total


def dashboard(user_id, source=None):
    where = "user_id = ? AND " + SOURCE_CONDITIONS[source]
    with connect() as connection:
        connection.execute("BEGIN")
        total, complaints, critical, positive = connection.execute(f"""
            SELECT COUNT(*), SUM(complaint), SUM(priority = 'Критический' AND status != 'Решено'), SUM(sentiment = 'Позитив')
            FROM appeals WHERE {where}
        """, (user_id,)).fetchone()
        emotions = dict(connection.execute(f"""
            SELECT emotion, COUNT(*) FROM appeals
            WHERE {where} GROUP BY emotion
        """, (user_id,)).fetchall())
        categories = dict(connection.execute(f"""
            SELECT category, COUNT(*) AS count FROM appeals WHERE {where} AND complaint = 1
            GROUP BY category ORDER BY count DESC, category
        """, (user_id,)).fetchall())
        today = datetime.now(LOCAL_TZ).date()
        days = {(today - timedelta(days=i)).isoformat(): 0 for i in range(6, -1, -1)}
        days.update(dict(connection.execute(f"""
            SELECT substr(created_at, 1, 10) AS day, COUNT(*) FROM appeals
            WHERE {where} AND created_at >= ? AND created_at < ? GROUP BY day
        """, (user_id, next(iter(days)), (today + timedelta(days=1)).isoformat())).fetchall()))
    return {
        "total": total, "complaint_rate": round(100 * complaints / total, 1) if total else None,
        "critical": critical or 0, "satisfaction": round(100 * positive / total, 1) if total else None,
        "emotions": emotions, "categories": categories, "days": days,
    }
