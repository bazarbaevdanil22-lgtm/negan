import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from . import analysis_profile, db

router = APIRouter(prefix="/api/auth", tags=["Аутентификация"])
COOKIE = "support_session"
SESSION_SECONDS = 7 * 24 * 60 * 60


class Credentials(BaseModel):
    login: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("login", mode="before")
    @classmethod
    def trim_login(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def reject_blank_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Введите пароль.")
        return value


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class Registration(Credentials, Profile):
    pass


def initialize():
    with db.connect() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS auth_users (
                id INTEGER PRIMARY KEY,
                login TEXT NOT NULL,
                login_key TEXT NOT NULL UNIQUE,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES auth_users(id),
                expires_at INTEGER NOT NULL
            );
        """)

        connection.execute("BEGIN IMMEDIATE")
        columns = {column["name"] for column in connection.execute("PRAGMA table_info(auth_users)")}
        if "name" not in columns:
            connection.execute("ALTER TABLE auth_users ADD COLUMN name TEXT")
        for name, column_type in (
            ("analysis_api_url", "TEXT"), ("analysis_model", "TEXT"), ("analysis_key", "BLOB"),
        ):
            if name not in columns:
                connection.execute(f"ALTER TABLE auth_users ADD COLUMN {name} {column_type}")


def password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024**2)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


SessionCookie = Annotated[str | None, Cookie(alias=COOKIE)]


def check_origin(request: Request):
    origin = request.headers.get("origin")
    allowed_origins = {str(request.base_url).rstrip("/")}
    if render_url := os.getenv("RENDER_EXTERNAL_URL"):
        allowed_origins.add(render_url.rstrip("/"))
    if origin is not None and origin not in allowed_origins:
        raise HTTPException(403, "Недопустимый источник запроса.")


def current_user(session: SessionCookie = None) -> sqlite3.Row | None:
    if not session:
        return None
    with db.connect() as connection:
        user = connection.execute("""
            SELECT auth_users.id, login, name FROM auth_sessions JOIN auth_users ON auth_users.id = auth_sessions.user_id
            WHERE token_hash = ? AND expires_at > ?
        """, (token_hash(session), int(time.time()))).fetchone()
    return user


def current_login(session: SessionCookie = None) -> str | None:
    user = current_user(session)
    return user["login"] if user else None


def require_login(request: Request, session: SessionCookie = None):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        check_origin(request)
    user = current_user(session)
    if user is None:
        raise HTTPException(401, "Войдите в аккаунт.")
    return user["id"]


def start_session(connection, response: Response, user_id: int, previous: str | None):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    connection.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now,))
    if previous:
        connection.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash(previous),))
    connection.execute("INSERT INTO auth_sessions VALUES (?, ?, ?)",
                       (token_hash(token), user_id, now + SESSION_SECONDS))
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="lax",
                        secure=os.getenv("SUPPORT_SECURE_COOKIE") == "1")


@router.post("/register", status_code=201)
def register(credentials: Registration, request: Request, response: Response, session: SessionCookie = None):
    check_origin(request)
    salt = secrets.token_bytes(16)
    digest = password_hash(credentials.password, salt)
    with db.connect() as connection:
        user = connection.execute("""
            INSERT INTO auth_users (login, login_key, salt, password_hash, name)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(login_key) DO NOTHING
        """, (credentials.login, credentials.login.casefold(), salt, digest, credentials.name))
        if not user.rowcount:
            raise HTTPException(409, "Этот логин уже занят.")
        start_session(connection, response, user.lastrowid, session)
    return {"login": credentials.login}


@router.post("/login")
def login(credentials: Credentials, request: Request, response: Response, session: SessionCookie = None):
    check_origin(request)
    with db.connect() as connection:
        user = connection.execute(
            "SELECT id, login, salt, password_hash FROM auth_users WHERE login_key = ?",
            (credentials.login.casefold(),),
        ).fetchone()
    digest = password_hash(credentials.password, user["salt"] if user else bytes(16))
    if user is None or not hmac.compare_digest(user["password_hash"], digest):
        raise HTTPException(401, "Неверный логин или пароль.")
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        current = connection.execute("SELECT password_hash FROM auth_users WHERE id = ?", (user["id"],)).fetchone()
        if current is None or not hmac.compare_digest(current["password_hash"], digest):
            raise HTTPException(401, "Неверный логин или пароль.")
        start_session(connection, response, user["id"], session)
    return {"login": user["login"]}


@router.get("/session")
def session_info(response: Response, session: SessionCookie = None):
    response.headers["Cache-Control"] = "no-store"
    user = current_user(session)
    return {"login": user["login"], "name": user["name"]} if user else {"login": None, "name": None}


@router.post("/profile")
def update_profile(profile: Profile, request: Request, session: SessionCookie = None):
    user_id = require_login(request, session)
    with db.connect() as connection:
        connection.execute("UPDATE auth_users SET name = ? WHERE id = ?", (profile.name, user_id))
    return profile


@router.get("/analysis-settings", response_model=analysis_profile.Settings)
def analysis_settings(request: Request, session: SessionCookie = None):
    return analysis_profile.get(require_login(request, session))


@router.post("/analysis-settings", response_model=analysis_profile.Settings)
def update_analysis_settings(settings: analysis_profile.Update, request: Request, session: SessionCookie = None):
    return analysis_profile.save(require_login(request, session), settings)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return Credentials.reject_blank_password(value)


@router.post("/password", status_code=204)
def change_password(body: PasswordChange, request: Request, response: Response, session: SessionCookie = None):
    user_id = require_login(request, session)
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        user = connection.execute("SELECT salt, password_hash FROM auth_users WHERE id = ?", (user_id,)).fetchone()
        digest = password_hash(body.current_password, user["salt"])
        if not hmac.compare_digest(user["password_hash"], digest):
            raise HTTPException(403, "Текущий пароль указан неверно.")
        salt = secrets.token_bytes(16)
        connection.execute("UPDATE auth_users SET salt = ?, password_hash = ? WHERE id = ?",
                           (salt, password_hash(body.new_password, salt), user_id))
        connection.execute("DELETE FROM auth_sessions WHERE user_id = ?", (user_id,))
        start_session(connection, response, user_id, session)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, session: SessionCookie = None):
    check_origin(request)
    if session:
        with db.connect() as connection:
            connection.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash(session),))
    response.delete_cookie(COOKIE, httponly=True, samesite="lax",
                           secure=os.getenv("SUPPORT_SECURE_COOKIE") == "1")
