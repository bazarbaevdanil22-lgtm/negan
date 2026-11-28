"""Send an operator-approved reply through the original mailbox."""

import os
import re
import smtplib
import ssl
from email.message import EmailMessage

from cryptography.fernet import InvalidToken
from fastapi import HTTPException

from .mailboxes import cipher

SMTP_HOSTS = {
    "imap.gmail.com": "smtp.gmail.com",
    "imap.yandex.com": "smtp.yandex.com",
    "imap.yandex.ru": "smtp.yandex.ru",
    "imap.ya.ru": "smtp.yandex.ru",
    "imap.mail.ru": "smtp.mail.ru",
}
ADDRESS = re.compile(r"[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+")
MESSAGE_ID = re.compile(r"<[^<>\s]+@[^<>\s]+>")


def can_send(row):
    recipient = row["email_sender"] or ""
    return bool(row["email_secret"] and row["email_host"] in SMTP_HOSTS
                and recipient.isascii() and ADDRESS.fullmatch(recipient))


def send(row, text):
    if os.getenv("RENDER") and os.getenv("SUPPORT_SMTP_ENABLED") != "1":
        raise HTTPException(503, "На этом сервере SMTP недоступен. Скопируйте ответ для отправки из почты.")
    try:
        password = cipher().decrypt(row["email_secret"]).decode()
        message = EmailMessage()
        message["From"] = row["email_address"]
        message["To"] = row["email_sender"]
        subject = row["email_subject"] or "Обращение в поддержку"
        message["Subject"] = subject if subject.casefold().startswith("re:") else "Re: " + subject
        parent = row["email_message_id"] or ""
        if MESSAGE_ID.fullmatch(parent):
            message["In-Reply-To"] = parent
            message["References"] = parent
        message.set_content(text)
        with smtplib.SMTP_SSL(SMTP_HOSTS[row["email_host"]], 465,
                             timeout=8, context=ssl.create_default_context()) as smtp:
            smtp.login(row["email_address"], password)
            if smtp.send_message(message):
                raise smtplib.SMTPException("Recipient refused")
    except (OSError, ValueError, InvalidToken, smtplib.SMTPException):
        raise HTTPException(502, "Почтовый сервер не принял ответ. Проверьте доступ к SMTP и пароль приложения.") from None
