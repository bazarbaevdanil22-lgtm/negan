import base64
import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import Request
from fastapi.responses import RedirectResponse

from . import auth, db

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
FLOW_COOKIE = "support_google_flow"
FLOW_PATH = "/api/auth/google"
FLOW_SECONDS = 600


@dataclass(frozen=True)
class GoogleConfig:
    client_id: str
    client_secret: str
    redirect_uri: str


def config() -> GoogleConfig | None:
    client_id = os.getenv("SUPPORT_GOOGLE_CLIENT_ID")
    client_secret = os.getenv("SUPPORT_GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        return None
    redirect_uri = os.getenv(
        "SUPPORT_GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/auth/google/callback"
    )
    return GoogleConfig(client_id, client_secret, redirect_uri)


def initialize():
    with db.connect() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS auth_google_users (
                subject TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL UNIQUE REFERENCES auth_users(id)
            );
            CREATE TABLE IF NOT EXISTS auth_google_flows (
                state_hash TEXT PRIMARY KEY,
                browser_hash TEXT NOT NULL,
                nonce TEXT NOT NULL,
                verifier TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            );
        """)


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303, headers={
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
    })


def finish(error: str | None = None) -> RedirectResponse:
    response = redirect("/?" + urlencode({"google_error": error}) if error else "/")
    response.delete_cookie(FLOW_COOKIE, path=FLOW_PATH, httponly=True, samesite="lax",
                           secure=os.getenv("SUPPORT_SECURE_COOKIE") == "1")
    return response


@auth.router.get("/google/start", include_in_schema=False)
def start():
    settings = config()
    if settings is None:
        return finish("unconfigured")

    state, browser, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    now = int(time.time())
    with db.connect() as connection:
        connection.execute("DELETE FROM auth_google_flows WHERE expires_at <= ?", (now,))
        connection.execute("INSERT INTO auth_google_flows VALUES (?, ?, ?, ?, ?)",
                           (auth.token_hash(state), auth.token_hash(browser), nonce, verifier, now + FLOW_SECONDS))

    response = redirect(AUTHORIZE_URL + "?" + urlencode({
        "client_id": settings.client_id, "redirect_uri": settings.redirect_uri,
        "response_type": "code", "scope": "openid profile", "state": state, "nonce": nonce,
        "code_challenge": challenge, "code_challenge_method": "S256",
    }))
    response.set_cookie(FLOW_COOKIE, browser, max_age=FLOW_SECONDS, path=FLOW_PATH,
                        httponly=True, samesite="lax", secure=os.getenv("SUPPORT_SECURE_COOKIE") == "1")
    return response


def consume_flow(state: str | None, browser: str | None):
    if not state or not browser:
        return None
    with db.connect() as connection:
        return connection.execute("""
            DELETE FROM auth_google_flows
            WHERE state_hash = ? AND browser_hash = ? AND expires_at > ?
            RETURNING nonce, verifier
        """, (auth.token_hash(state), auth.token_hash(browser), int(time.time()))).fetchone()


def google_profile(settings: GoogleConfig, code: str, verifier: str, nonce: str) -> tuple[str, str]:
    with httpx.Client(timeout=10) as client:
        response = client.post(TOKEN_URL, data={
            "code": code, "client_id": settings.client_id, "client_secret": settings.client_secret,
            "redirect_uri": settings.redirect_uri, "grant_type": "authorization_code",
            "code_verifier": verifier,
        })
        response.raise_for_status()
        token = response.json()["id_token"]
        header = jwt.get_unverified_header(token)
        keys = client.get(KEYS_URL)
        keys.raise_for_status()
        key = next((key for key in jwt.PyJWKSet.from_dict(keys.json()).keys
                    if key.key_id == header.get("kid") and key.algorithm_name == "RS256"), None)
        if key is None:
            raise ValueError("Unknown Google signing key")
        claims = jwt.decode(
            token, key.key, algorithms=["RS256"], audience=settings.client_id,
            issuer=("https://accounts.google.com", "accounts.google.com"),
            options={"require": ["iss", "sub", "aud", "exp", "iat", "nonce"], "strict_aud": True},
        )
    claim_nonce = claims["nonce"]
    subject = claims["sub"]
    if (not isinstance(claim_nonce, str) or not hmac.compare_digest(claim_nonce.encode(), nonce.encode())
            or not isinstance(subject, str) or not subject or len(subject) > 255
            or claims.get("azp", settings.client_id) != settings.client_id):
        raise ValueError("Invalid Google identity")
    name = claims.get("name")
    return subject, (name.strip()[:80] if isinstance(name, str) else "") or "Пользователь Google"


def sign_in(subject: str, name: str, session: str | None) -> RedirectResponse:
    response = finish()
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        user = connection.execute("SELECT user_id FROM auth_google_users WHERE subject = ?", (subject,)).fetchone()
        if user is None:
            # The existing users table requires password columns. An empty digest cannot match scrypt.
            user_id = connection.execute("""
                INSERT INTO auth_users (login, login_key, salt, password_hash) VALUES (?, ?, ?, ?)
            """, (name, "google:" + secrets.token_urlsafe(32), secrets.token_bytes(16), b"")).lastrowid
            connection.execute("INSERT INTO auth_google_users VALUES (?, ?)", (subject, user_id))
        else:
            user_id = user["user_id"]
            connection.execute("UPDATE auth_users SET login = ? WHERE id = ?", (name, user_id))
        auth.start_session(connection, response, user_id, session)
    return response


@auth.router.get("/google/callback", include_in_schema=False)
def callback(request: Request, state: str | None = None, code: str | None = None,
             error: str | None = None, session: auth.SessionCookie = None):
    settings = config()
    if settings is None:
        return finish("unconfigured")

    flow = consume_flow(state, request.cookies.get(FLOW_COOKIE))
    if flow is None:
        return finish("expired")
    if error == "access_denied":
        return finish("cancelled")
    if error or not code:
        return finish("failed")

    try:
        subject, name = google_profile(settings, code, flow["verifier"], flow["nonce"])
    except (httpx.HTTPError, jwt.PyJWTError, KeyError, TypeError, ValueError):
        return finish("failed")
    return sign_in(subject, name, session)
