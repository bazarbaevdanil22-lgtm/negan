from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import auth, db, telegram
from .models import Appeal, TicketStatus
from .nlp import NEXT_STEP

router = APIRouter(prefix="/api/tickets", tags=["Обращения"])
CurrentUser = Annotated[int, Depends(auth.require_login)]


class StatusUpdate(BaseModel):
    status: TicketStatus


class Reply(BaseModel, str_strip_whitespace=True):
    text: str = Field(min_length=1, max_length=4096)
    status: Literal["В работе", "Решено"] = "В работе"
    request_id: UUID | None = None


class Message(BaseModel):
    direction: Literal["incoming", "outgoing"]
    text: str
    created_at: datetime


class TicketDetail(BaseModel):
    ticket: Appeal
    messages: list[Message]
    can_reply: bool


def owned_ticket(connection, ticket_id, user_id):
    row = connection.execute("""
        SELECT a.*, b.is_active AS bot_active, b.bot_token
        FROM appeals a LEFT JOIN telegram_bots b ON b.id = a.bot_id AND b.user_id = a.user_id
        WHERE a.id = ? AND a.user_id = ?
    """, (ticket_id, user_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Обращение не найдено.")
    return row


def can_reply(row):
    return bool(row["channel"] == "Telegram" and row["client_chat_id"] is not None and row["bot_active"])


@router.get("/{ticket_id}", response_model=TicketDetail)
def details(ticket_id: int, user_id: CurrentUser):
    with db.connect() as connection:
        connection.execute("BEGIN")
        row = owned_ticket(connection, ticket_id, user_id)
        messages = connection.execute("""
            SELECT direction, text, created_at FROM ticket_messages WHERE ticket_id = ? ORDER BY id
        """, (ticket_id,)).fetchall()
        return TicketDetail(ticket=db.as_appeal(row), messages=[Message(**message) for message in messages],
                            can_reply=can_reply(row))


@router.post("/{ticket_id}/status", response_model=Appeal)
def set_status(ticket_id: int, body: StatusUpdate, user_id: CurrentUser):
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = owned_ticket(connection, ticket_id, user_id)
        connection.execute("UPDATE appeals SET status = ? WHERE id = ? AND user_id = ?",
                           (body.status, ticket_id, user_id))
        return db.as_appeal(row).model_copy(update={"status": body.status})


@router.post("/{ticket_id}/reply", response_model=Appeal)
def reply(ticket_id: int, body: Reply, user_id: CurrentUser):
    request_id = str(body.request_id) if body.request_id else None
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = owned_ticket(connection, ticket_id, user_id)
        if request_id:
            previous = connection.execute(
                "SELECT ticket_id, text FROM ticket_messages WHERE request_id = ?", (request_id,),
            ).fetchone()
            if previous is not None:
                if previous["ticket_id"] != ticket_id or previous["text"] != body.text:
                    raise HTTPException(409, "Этот запрос уже использован.")
                return db.as_appeal(row)
        if not can_reply(row):
            raise HTTPException(409, "Для отправки ответа нужен активный Telegram-бот этого обращения.")
        message_id = telegram.send_message(row["bot_token"], row["client_chat_id"], body.text)
        connection.execute("""
            INSERT INTO ticket_messages (ticket_id, direction, text, created_at, telegram_message_id, request_id)
            VALUES (?, 'outgoing', ?, ?, ?, ?)
        """, (ticket_id, body.text, datetime.now(db.LOCAL_TZ).isoformat(), message_id, request_id))
        connection.execute("UPDATE appeals SET status = ? WHERE id = ? AND user_id = ?",
                           (body.status, ticket_id, user_id))
        return db.as_appeal(row).model_copy(update={"status": body.status})


@router.post("/{ticket_id}/draft")
def draft(ticket_id: int, user_id: CurrentUser):
    with db.connect() as connection:
        ticket = db.as_appeal(owned_ticket(connection, ticket_id, user_id))
    if ticket.emotion == "Гнев":
        intro = "Здравствуйте! Простите, что вам пришлось столкнуться с этой ситуацией. Понимаем, как сильно это могло вас расстроить."
    elif ticket.emotion == "Тревога/Страх":
        intro = "Здравствуйте! Простите, что эта ситуация заставила вас переживать. Мы внимательно разберёмся в том, что произошло."
    elif ticket.emotion == "Разочарование":
        intro = "Здравствуйте! Нам жаль, что мы не оправдали ваших ожиданий. Спасибо, что рассказали об этом."
    elif ticket.emotion == "Раздражение":
        intro = "Здравствуйте! Извините за неудобства. Понимаем, как неприятно снова тратить время на эту проблему."
    else:
        return {"text": ticket.draft}
    return {"text": f"{intro} {NEXT_STEP[ticket.category]}"}
