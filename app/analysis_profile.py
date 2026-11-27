import logging

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from pydantic import BaseModel, Field, SecretStr

from . import db
from .nlp import Analyzer, allowed_api_urls, analysis_setting
from .storage_keys import storage_cipher

logger = logging.getLogger(__name__)


class Settings(BaseModel):
    api_url: str = ""
    model: str = ""
    has_api_key: bool = False


class Update(BaseModel, str_strip_whitespace=True):
    api_url: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=200)
    api_key: SecretStr | None = None
    remove_api_key: bool = False


def encryption() -> Fernet:
    key = analysis_setting("SUPPORT_PROFILE_KEY") or analysis_setting("SUPPORT_TELEGRAM_KEY")
    try:
        return storage_cipher(key, b"profile")
    except ValueError:
        raise HTTPException(503, "На сервере не настроено шифрование ключей API.") from None


def stored(connection, user_id: int):
    return connection.execute("""
        SELECT analysis_api_url, analysis_model, analysis_key FROM auth_users WHERE id = ?
    """, (user_id,)).fetchone()


def get(user_id: int) -> Settings:
    with db.connect() as connection:
        row = stored(connection, user_id)
    return Settings(api_url=row["analysis_api_url"] or "", model=row["analysis_model"] or "",
                    has_api_key=row["analysis_key"] is not None)


def save(user_id: int, update: Update) -> Settings:
    url = update.api_url.rstrip("/")
    key = update.api_key.get_secret_value().strip() if update.api_key else ""
    if url and url not in allowed_api_urls():
        raise HTTPException(422, "Укажите адрес OpenAI или адрес, настроенный на сервере.")
    if not url and (key or update.model):
        raise HTTPException(422, "Укажите адрес API для этой модели и ключа.")
    if key and (len(key) > 2048 or any(not 33 <= ord(char) <= 126 for char in key)):
        raise HTTPException(422, "API-ключ должен содержать только печатные латинские символы без пробелов.")
    if key and update.remove_api_key:
        raise HTTPException(422, "Вставьте новый ключ или отметьте удаление сохранённого.")
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        previous = stored(connection, user_id)
        encrypted_key = previous["analysis_key"] if url == previous["analysis_api_url"] else None
        if key:
            encrypted_key = encryption().encrypt(key.encode())
        elif update.remove_api_key:
            encrypted_key = None
        connection.execute("""
            UPDATE auth_users SET analysis_api_url = ?, analysis_model = ?, analysis_key = ? WHERE id = ?
        """, (url or None, update.model or None, encrypted_key, user_id))
    return Settings(api_url=url, model=update.model, has_api_key=encrypted_key is not None)


def analyzer_for(user_id: int) -> Analyzer:
    with db.connect() as connection:
        row = stored(connection, user_id)
    if row is None:
        return Analyzer()
    url, model, encrypted_key = row
    key = None
    if encrypted_key is not None and url in allowed_api_urls():
        try:
            key = encryption().decrypt(encrypted_key).decode()
        except (HTTPException, InvalidToken, UnicodeDecodeError):
            logger.warning("Не удалось прочитать сохранённый ключ API для аккаунта %s.", user_id)
            key = ""
    return Analyzer(url, api_key=key, model=model)
