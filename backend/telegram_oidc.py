# -*- coding: utf-8 -*-
"""Telegram OpenID Connect browser login for FX Music Player.

The browser never receives the Telegram Client Secret. OAuth state, PKCE
verifiers, one-time handoff codes and opaque API sessions are kept server-side.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from flask import Blueprint, current_app, jsonify, make_response, redirect, request


TELEGRAM_ISSUER = "https://oauth.telegram.org"
TELEGRAM_AUTH_URL = TELEGRAM_ISSUER + "/auth"
TELEGRAM_TOKEN_URL = TELEGRAM_ISSUER + "/token"
TELEGRAM_JWKS_URL = TELEGRAM_ISSUER + "/.well-known/jwks.json"

OIDC_STATE_TTL_SECONDS = 10 * 60
LOGIN_CODE_TTL_SECONDS = 2 * 60
AUTH_SESSION_TTL_SECONDS = 30 * 24 * 60 * 60
STATE_COOKIE_NAME = "fx_telegram_oidc_state"
SESSION_HEADER_PREFIX = "Bearer "


def utc_timestamp_text() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_auth_token(value: str) -> str:
    """Return a one-way digest suitable for storing opaque bearer tokens."""
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


def ensure_telegram_oidc_schema(conn) -> None:
    """Create additive login/session tables without changing existing user data."""
    conn.execute(
        """CREATE TABLE IF NOT EXISTS telegram_oidc_states (
            state_hash TEXT PRIMARY KEY,
            code_verifier TEXT NOT NULL,
            nonce TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS telegram_auth_codes (
            code_hash TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            telegram_user_id TEXT NOT NULL,
            user_data TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS auth_sessions (
            token_hash TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            telegram_user_id TEXT NOT NULL,
            user_data TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            last_used_at INTEGER NOT NULL,
            revoked_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_telegram_auth_codes_expiry ON telegram_auth_codes(expires_at)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_auth_sessions_user_expiry ON auth_sessions(user_id, expires_at)"
    )


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _make_pkce_pair() -> tuple[str, str]:
    verifier = _b64url(secrets.token_bytes(64))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge


def _safe_frontend_redirect(frontend_url: str, parameter: str, value: str):
    """Build a fixed-origin return URL; never accept a browser-supplied redirect."""
    parts = urlsplit(frontend_url)
    query = [(key, item) for key, item in parse_qsl(parts.query, keep_blank_values=True)
             if key != parameter]
    query.append((parameter, value))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def _frontend_response(frontend_url: str, parameter: str, value: str):
    response = redirect(_safe_frontend_redirect(frontend_url, parameter, value), code=302)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.delete_cookie(
        STATE_COOKIE_NAME,
        path="/api/auth/telegram/callback",
        secure=True,
        httponly=True,
        samesite="Lax",
    )
    return response


def _exchange_telegram_code(
    *,
    code: str,
    code_verifier: str,
    nonce: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
) -> Dict[str, Any]:
    """Exchange the authorization code and cryptographically validate its ID token."""
    response = requests.post(
        TELEGRAM_TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "code_verifier": code_verifier,
        },
        auth=(client_id, client_secret),
        timeout=(5, 15),
    )
    response.raise_for_status()
    payload = response.json()
    id_token = str(payload.get("id_token") or "").strip()
    if not id_token:
        raise ValueError("Telegram did not return an ID token")

    # PyJWT is imported lazily so deployments without OIDC configured can still
    # start the existing Mini App API. Production setup installs PyJWT[crypto].
    import jwt

    header = jwt.get_unverified_header(id_token)
    algorithm = str(header.get("alg") or "")
    # Telegram supports these signing algorithms. Keep a fixed allow-list:
    # never let the untrusted JWT header choose an arbitrary algorithm.
    if algorithm not in {"RS256", "ES256", "ES256K", "EdDSA"}:
        raise ValueError("Unsupported Telegram ID token signing algorithm")

    jwks_client = jwt.PyJWKClient(TELEGRAM_JWKS_URL, cache_jwk_set=True, lifespan=3600)
    signing_key = jwks_client.get_signing_key_from_jwt(id_token)
    claims = jwt.decode(
        id_token,
        signing_key.key,
        algorithms=["RS256"],
        audience=client_id,
        issuer=TELEGRAM_ISSUER,
        leeway=60,
        options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]},
    )
    if not hmac.compare_digest(str(claims.get("nonce") or ""), nonce):
        raise ValueError("Telegram ID token nonce does not match the login request")
    issued_at = int(claims.get("iat") or 0)
    if issued_at > int(time.time()) + 60:
        raise ValueError("Telegram ID token was issued in the future")
    return claims


def _user_data_from_claims(claims: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    # Telegram's profile scope returns the real Bot API user ID in the id claim.
    # OIDC sub is a separate subject identifier and must not be used as a fallback.
    raw_id = claims.get("id")
    telegram_user_id = str(raw_id or "").strip()
    if not telegram_user_id.isdigit() or len(telegram_user_id) > 20:
        raise ValueError("Telegram user ID is missing or invalid")

    full_name = str(claims.get("name") or "").strip()
    given_name = str(claims.get("given_name") or "").strip()
    family_name = str(claims.get("family_name") or "").strip()
    if not given_name and full_name:
        name_parts = full_name.split()
        given_name = name_parts[0]
        if not family_name and len(name_parts) > 1:
            family_name = " ".join(name_parts[1:])

    username = str(claims.get("preferred_username") or "").strip().lstrip("@")
    picture = str(claims.get("picture") or "").strip()
    if len(given_name) > 100 or len(family_name) > 100:
        raise ValueError("Telegram profile name is invalid")
    if len(username) > 64:
        username = username[:64]
    if len(picture) > 1200 or (picture and not picture.startswith("https://")):
        picture = ""

    return telegram_user_id, {
        "id": telegram_user_id,
        "first_name": given_name,
        "last_name": family_name,
        "username": username,
        "photo_url": picture,
    }


def create_telegram_oidc_blueprint(
    *,
    db_session: Callable,
    ensure_user_identity: Callable,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    frontend_url: str,
    utc_now: Callable = utc_timestamp_text,
) -> Blueprint:
    """Create Telegram OIDC start, callback, code-redemption and logout routes."""
    bp = Blueprint("telegram_oidc", __name__)

    @bp.get("/api/auth/telegram/start")
    def telegram_oidc_start():
        if not client_id or not client_secret:
            return jsonify({
                "status": "error",
                "code": "TELEGRAM_OIDC_NOT_CONFIGURED",
                "message": "Telegram website login is not configured on the server.",
            }), 503

        verifier, challenge = _make_pkce_pair()
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        now = int(time.time())
        try:
            with db_session() as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("DELETE FROM telegram_oidc_states WHERE expires_at <= ?", (now,))
                conn.execute(
                    """INSERT INTO telegram_oidc_states
                       (state_hash, code_verifier, nonce, expires_at, created_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (hash_auth_token(state), verifier, nonce, now + OIDC_STATE_TTL_SECONDS, utc_now()),
                )
        except Exception:
            current_app.logger.exception("Could not create Telegram OIDC state")
            return jsonify({"status": "error", "message": "Не удалось начать вход через Telegram."}), 500

        authorization_url = TELEGRAM_AUTH_URL + "?" + urlencode({
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid profile",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "nonce": nonce,
        })
        response = redirect(authorization_url, code=302)
        response.set_cookie(
            STATE_COOKIE_NAME,
            state,
            max_age=OIDC_STATE_TTL_SECONDS,
            secure=True,
            httponly=True,
            samesite="Lax",
            path="/api/auth/telegram/callback",
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @bp.get("/api/auth/telegram/callback")
    def telegram_oidc_callback():
        state = str(request.args.get("state") or "")
        code = str(request.args.get("code") or "")
        error = str(request.args.get("error") or "")
        cookie_state = str(request.cookies.get(STATE_COOKIE_NAME) or "")

        if error:
            return _frontend_response(frontend_url, "fx_login_error", "cancelled")
        if not state or not code or not cookie_state:
            return _frontend_response(frontend_url, "fx_login_error", "invalid_state")
        if not hmac.compare_digest(state, cookie_state):
            return _frontend_response(frontend_url, "fx_login_error", "invalid_state")

        now = int(time.time())
        try:
            with db_session() as conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    """SELECT code_verifier, nonce, expires_at
                       FROM telegram_oidc_states WHERE state_hash=?""",
                    (hash_auth_token(state),),
                ).fetchone()
                conn.execute(
                    "DELETE FROM telegram_oidc_states WHERE state_hash=?",
                    (hash_auth_token(state),),
                )
                if not row or int(row["expires_at"]) <= now:
                    return _frontend_response(frontend_url, "fx_login_error", "expired")
                verifier = str(row["code_verifier"])
                nonce = str(row["nonce"])

            claims = _exchange_telegram_code(
                code=code,
                code_verifier=verifier,
                nonce=nonce,
                client_id=client_id,
                client_secret=client_secret,
                redirect_uri=redirect_uri,
            )
            telegram_user_id, user_data = _user_data_from_claims(claims)
            with db_session() as conn:
                conn.execute("BEGIN IMMEDIATE")
                user_id = ensure_user_identity(conn, telegram_user_id)
                handoff_code = secrets.token_urlsafe(32)
                conn.execute(
                    """INSERT INTO telegram_auth_codes
                       (code_hash, user_id, telegram_user_id, user_data, expires_at, created_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        hash_auth_token(handoff_code),
                        user_id,
                        telegram_user_id,
                        json.dumps(user_data, ensure_ascii=False),
                        now + LOGIN_CODE_TTL_SECONDS,
                        utc_now(),
                    ),
                )
            return _frontend_response(frontend_url, "fx_login_code", handoff_code)
        except Exception as exc:
            current_app.logger.warning(
                "Telegram OIDC callback failed (%s)", type(exc).__name__, exc_info=True
            )
            return _frontend_response(frontend_url, "fx_login_error", "verification_failed")

    @bp.post("/api/auth/telegram/exchange")
    def telegram_oidc_exchange():
        body = request.get_json(silent=True) or {}
        handoff_code = str(body.get("code") or "").strip()
        if not handoff_code or len(handoff_code) > 256:
            return jsonify({"status": "error", "message": "Код входа отсутствует или некорректен."}), 400

        now = int(time.time())
        try:
            with db_session() as conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    """SELECT user_id, telegram_user_id, user_data, expires_at
                       FROM telegram_auth_codes WHERE code_hash=?""",
                    (hash_auth_token(handoff_code),),
                ).fetchone()
                if not row or int(row["expires_at"]) <= now:
                    conn.execute(
                        "DELETE FROM telegram_auth_codes WHERE code_hash=?",
                        (hash_auth_token(handoff_code),),
                    )
                    return jsonify({"status": "error", "message": "Код входа истёк. Повтори вход через Telegram."}), 400

                conn.execute(
                    "DELETE FROM telegram_auth_codes WHERE code_hash=?",
                    (hash_auth_token(handoff_code),),
                )
                session_token = secrets.token_urlsafe(48)
                expires_at = now + AUTH_SESSION_TTL_SECONDS
                conn.execute(
                    """INSERT INTO auth_sessions
                       (token_hash, user_id, telegram_user_id, user_data, created_at,
                        expires_at, last_used_at, revoked_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, NULL)""",
                    (
                        hash_auth_token(session_token),
                        str(row["user_id"]),
                        str(row["telegram_user_id"]),
                        str(row["user_data"]),
                        utc_now(),
                        expires_at,
                        now,
                    ),
                )
            return jsonify({
                "status": "ok",
                "access_token": session_token,
                "token_type": "Bearer",
                "expires_in": AUTH_SESSION_TTL_SECONDS,
            })
        except Exception:
            current_app.logger.exception("Telegram login-code exchange failed")
            return jsonify({"status": "error", "message": "Не удалось завершить вход через Telegram."}), 500

    @bp.post("/api/auth/telegram/logout")
    def telegram_oidc_logout():
        authorization = str(request.headers.get("Authorization") or "")
        token = authorization[len(SESSION_HEADER_PREFIX):].strip() \
            if authorization.startswith(SESSION_HEADER_PREFIX) else ""
        if token:
            try:
                with db_session() as conn:
                    conn.execute(
                        "UPDATE auth_sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL",
                        (utc_now(), hash_auth_token(token)),
                    )
            except Exception:
                current_app.logger.exception("Telegram session revocation failed")
                return jsonify({"status": "error", "message": "Не удалось завершить сессию на сервере."}), 500
        return jsonify({"status": "ok"})

    return bp
