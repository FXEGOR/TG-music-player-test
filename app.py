# -*- coding: utf-8 -*-
"""FX Music Player test backend.

This version keeps the existing SQLite data and API payload format, while
adding Telegram WebApp authentication, safe stream URLs, and additive DB
migrations. Secrets should live in private_config.py or environment variables.
"""

from __future__ import annotations

import base64
import difflib
import hashlib
import hmac
import io
import json
import logging
import os
import re
import sqlite3
import time
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple
from urllib.parse import parse_qsl, urlparse

import requests
from flask import Flask, Response, g, jsonify, request, send_file, stream_with_context

from backend.catalog_admin import create_catalog_admin_blueprint, parse_admin_ids
from backend.catalog_db import connect_catalog_db
from backend.user_media import delete_personal_tg_media
from backend.media_artwork import MutagenFile, extract_embedded_cover
from backend.catalog_intake import find_catalog_matches
from flask_cors import CORS
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

try:
    import private_config  # This file must NOT be committed to GitHub.
except ImportError:
    private_config = None


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("FX_DB_PATH") or (BASE_DIR / "backups.db"))


def _setting(name: str, default: Any = None) -> Any:
    env_value = os.environ.get(name)
    if env_value not in (None, ""):
        return env_value
    if private_config is not None and hasattr(private_config, name):
        return getattr(private_config, name)
    return default


BOT_TOKEN = str(_setting("BOT_TOKEN", "") or "").strip()
APP_SECRET_KEY = str(_setting("APP_SECRET_KEY", "") or "").strip()
TELEGRAM_WEBHOOK_SECRET = str(_setting("TELEGRAM_WEBHOOK_SECRET", "") or "").strip()
TELEGRAM_PROXY_URL = str(_setting("TELEGRAM_PROXY_URL", "") or "").strip()
PA_PROXY_SETTING = _setting("PA_PROXY", None)
MEDIA_GATEWAY_URL = str(_setting("MEDIA_GATEWAY_URL", "") or "").strip().rstrip("/")
MEDIA_GATEWAY_SECRET = str(_setting("MEDIA_GATEWAY_SECRET", "") or "").strip()
CORS_ALLOWED_ORIGINS = _setting("CORS_ALLOWED_ORIGINS", "*")

if isinstance(CORS_ALLOWED_ORIGINS, str):
    CORS_ALLOWED_ORIGINS = [x.strip() for x in CORS_ALLOWED_ORIGINS.split(",") if x.strip()]

if not APP_SECRET_KEY:
    # Stable fallback derived from the full private bot token. A dedicated
    # APP_SECRET_KEY in private_config.py is still preferred.
    APP_SECRET_KEY = (
        hmac.new(BOT_TOKEN.encode("utf-8"), b"FX-MusicPlayer-stream-signing-v1", hashlib.sha256).hexdigest()
        if BOT_TOKEN else "local-development-only-change-before-use"
    )
    logger_message = "APP_SECRET_KEY is not set; using a stable key derived from BOT_TOKEN"
    print(logger_message)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
CORS(
    app,
    resources={r"/api/.*": {"origins": CORS_ALLOWED_ORIGINS}},
    allow_headers=["Content-Type", "X-Telegram-Init-Data", "Range"],
    expose_headers=["Content-Length", "Content-Range", "Accept-Ranges", "Server-Timing"],
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"],
)

logging.basicConfig(level=logging.INFO)
logger = app.logger

_gateway_url_parts = urlparse(MEDIA_GATEWAY_URL) if MEDIA_GATEWAY_URL else None
MEDIA_GATEWAY_ENABLED = bool(
    _gateway_url_parts
    and _gateway_url_parts.scheme == "https"
    and _gateway_url_parts.netloc
    and len(MEDIA_GATEWAY_SECRET) >= 32
)
if (MEDIA_GATEWAY_URL or MEDIA_GATEWAY_SECRET) and not MEDIA_GATEWAY_ENABLED:
    logger.warning(
        "Media gateway settings are incomplete or invalid; keeping the existing PythonAnywhere stream"
    )

VIDEO_EXTS = (".mp4", ".webm", ".mov", ".m4v")
AUDIO_EXTS = (".mp3", ".m4a", ".ogg", ".oga", ".wav", ".flac", ".aac")
INIT_DATA_MAX_AGE_SECONDS = 24 * 60 * 60
STREAM_TOKEN_MAX_AGE_SECONDS = 12 * 60 * 60
DB_SCHEMA_VERSION = 4
TELEGRAM_GET_MAX_ATTEMPTS = 3
TELEGRAM_FILE_MAX_ATTEMPTS = 3
OUTBOX_MAX_ATTEMPTS = 12
OUTBOX_LEASE_SECONDS = 120
COVER_NOT_FOUND_TTL_SECONDS = 30 * 24 * 60 * 60
COVER_ERROR_RETRY_SECONDS = 15 * 60
COVER_SEARCH_TIMEOUT = (3.5, 5.5)

HTTP_PROXIES = None
if isinstance(PA_PROXY_SETTING, dict) and PA_PROXY_SETTING:
    # Supports the existing two-scheme PythonAnywhere proxy configuration.
    HTTP_PROXIES = PA_PROXY_SETTING
elif TELEGRAM_PROXY_URL:
    HTTP_PROXIES = {"http": TELEGRAM_PROXY_URL, "https": TELEGRAM_PROXY_URL}

stream_signer = URLSafeTimedSerializer(APP_SECRET_KEY, salt="fx-tg-media-stream-v1")
catalog_preview_signer = URLSafeTimedSerializer(APP_SECRET_KEY, salt="fx-catalog-preview-v1")
CATALOG_PREVIEW_TOKEN_MAX_AGE_SECONDS = 12 * 60 * 60


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def db_session():
    conn = db_connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def backup_database_before_migration() -> Optional[Path]:
    """Use SQLite's backup API so WAL data is included in the backup."""
    if not DB_PATH.exists() or DB_PATH.stat().st_size == 0:
        return None

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = DB_PATH.with_name(f"{DB_PATH.stem}.before_migration_{stamp}{DB_PATH.suffix}")
    source = sqlite3.connect(str(DB_PATH), timeout=30)
    target = sqlite3.connect(str(backup_path), timeout=30)
    try:
        source.backup(target)
        target.commit()
    finally:
        target.close()
        source.close()
    logger.info("SQLite migration backup created: %s", backup_path)
    return backup_path


def table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone()
    return row is not None


def table_columns(conn: sqlite3.Connection, table_name: str) -> set:
    if not table_exists(conn, table_name):
        return set()
    return {row["name"] for row in conn.execute(f'PRAGMA table_info("{table_name}")')}


def add_column_if_missing(
    conn: sqlite3.Connection, table_name: str, column_name: str, column_sql: str
) -> None:
    if column_name not in table_columns(conn, table_name):
        conn.execute(f'ALTER TABLE "{table_name}" ADD COLUMN {column_sql}')
        logger.info("Added missing SQLite column %s.%s", table_name, column_name)


def telegram_id_from_legacy(value: Any) -> Optional[str]:
    raw = str(value or "").strip()
    if raw.isdigit():
        return raw
    match = re.fullmatch(r"test_(\d+)", raw)
    if match:
        return match.group(1)
    return None


def ensure_user_identity(conn: sqlite3.Connection, telegram_id: str) -> str:
    """Create the future-proof internal user and Telegram identity mapping."""
    internal_id = f"tg:{telegram_id}"
    now = utc_now()
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id, created_at, updated_at) VALUES (?, ?, ?)",
        (internal_id, now, now),
    )
    conn.execute(
        """INSERT OR IGNORE INTO user_identities
           (provider, provider_user_id, user_id, created_at)
           VALUES ('telegram', ?, ?, ?)""",
        (telegram_id, internal_id, now),
    )
    conn.execute("UPDATE users SET updated_at=? WHERE user_id=?", (now, internal_id))
    return internal_id


def migrate_legacy_user_identities(conn: sqlite3.Connection) -> None:
    legacy_ids = set()
    for table in ("backups", "tg_media", "vk_tokens"):
        if table_exists(conn, table) and "user_id" in table_columns(conn, table):
            rows = conn.execute(f'SELECT DISTINCT user_id FROM "{table}"').fetchall()
            legacy_ids.update(str(row[0]) for row in rows if row[0] is not None)
        elif table == "vk_tokens" and table_exists(conn, table) and "tg_id" in table_columns(conn, table):
            rows = conn.execute("SELECT DISTINCT tg_id FROM vk_tokens").fetchall()
            legacy_ids.update(str(row[0]) for row in rows if row[0] is not None)

    for legacy_id in legacy_ids:
        telegram_id = telegram_id_from_legacy(legacy_id)
        if telegram_id:
            ensure_user_identity(conn, telegram_id)

    # Preserve the Telegram ↔ VK association for accounts that already have a
    # saved VK token. Conflicting VK IDs are logged, never silently reassigned.
    if table_exists(conn, "vk_tokens") and {"tg_id", "vk_user_id"}.issubset(table_columns(conn, "vk_tokens")):
        rows = conn.execute("SELECT tg_id, vk_user_id FROM vk_tokens WHERE vk_user_id IS NOT NULL AND vk_user_id != ''").fetchall()
        for row in rows:
            telegram_id = telegram_id_from_legacy(row["tg_id"])
            vk_user_id = str(row["vk_user_id"])
            if not telegram_id:
                continue
            internal_id = ensure_user_identity(conn, telegram_id)
            existing = conn.execute(
                "SELECT user_id FROM user_identities WHERE provider='vk' AND provider_user_id=?",
                (vk_user_id,),
            ).fetchone()
            if existing and existing["user_id"] != internal_id:
                logger.warning("VK identity %s is associated with more than one legacy Telegram account; not remapping", vk_user_id)
                continue
            conn.execute(
                "INSERT OR IGNORE INTO user_identities (provider, provider_user_id, user_id, created_at) VALUES ('vk', ?, ?, ?)",
                (vk_user_id, internal_id, utc_now()),
            )


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    existing_version = 0
    if DB_PATH.exists() and DB_PATH.stat().st_size:
        try:
            probe = sqlite3.connect(str(DB_PATH), timeout=15)
            existing_version = int(probe.execute("PRAGMA user_version").fetchone()[0])
            probe.close()
        except sqlite3.Error:
            logger.exception("Could not read SQLite user_version; refusing to migrate")
            raise

    if DB_PATH.exists() and DB_PATH.stat().st_size and existing_version < DB_SCHEMA_VERSION:
        backup_database_before_migration()

    conn = db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")

        # Keep all existing tables and records. CREATE IF NOT EXISTS is safe for
        # already-deployed databases.
        conn.execute(
            "CREATE TABLE IF NOT EXISTS backups (user_id TEXT PRIMARY KEY, data TEXT)"
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS vk_tokens (
                tg_id TEXT PRIMARY KEY,
                vk_token TEXT,
                vk_user_id TEXT
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS tg_media (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                media_type TEXT,
                title TEXT,
                artist TEXT,
                file_id TEXT,
                file_path TEXT,
                cover_url TEXT,
                thumb_file_id TEXT,
                thumb_file_path TEXT,
                created_at TEXT
            )"""
        )

        # Repair the old tg_media layout. In the first app.py the comma between
        # file_id and file_path was missing; SQLite treated the rest as part of
        # file_id's declared type. We add the real file_path column here.
        add_column_if_missing(conn, "tg_media", "file_path", "file_path TEXT")
        add_column_if_missing(conn, "tg_media", "cover_url", "cover_url TEXT")
        add_column_if_missing(conn, "tg_media", "thumb_file_id", "thumb_file_id TEXT")
        add_column_if_missing(conn, "tg_media", "thumb_file_path", "thumb_file_path TEXT")
        add_column_if_missing(conn, "tg_media", "cover_source", "cover_source TEXT")
        add_column_if_missing(conn, "tg_media", "cover_checked_at", "cover_checked_at TEXT")
        add_column_if_missing(conn, "tg_media", "cover_lookup_status", "cover_lookup_status TEXT")
        add_column_if_missing(conn, "tg_media", "cover_embedded_checked_at", "cover_embedded_checked_at TEXT")
        add_column_if_missing(conn, "tg_media", "created_at", "created_at TEXT")
        add_column_if_missing(conn, "backups", "updated_at", "updated_at TEXT")
        add_column_if_missing(conn, "vk_tokens", "updated_at", "updated_at TEXT")

        # Durable Telegram notification queue. Existing user/media tables are untouched.
        conn.execute(
            """CREATE TABLE IF NOT EXISTS telegram_outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                text TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                next_attempt_at TEXT NOT NULL,
                last_attempt_at TEXT,
                lease_until TEXT,
                sent_at TEXT,
                last_error TEXT
            )"""
        )

        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS user_identities (
                provider TEXT NOT NULL,
                provider_user_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (provider, provider_user_id),
                UNIQUE (user_id, provider),
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )"""
        )

        conn.execute("CREATE INDEX IF NOT EXISTS idx_tg_media_user_id ON tg_media(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tg_media_file_id ON tg_media(file_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_backups_updated_at ON backups(updated_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_vk_tokens_tg_id ON vk_tokens(tg_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_telegram_outbox_due ON telegram_outbox(status, next_attempt_at)")

        # Timestamp old rows without changing their user data or media IDs.
        conn.execute("UPDATE tg_media SET created_at=? WHERE created_at IS NULL", (utc_now(),))
        conn.execute("UPDATE backups SET updated_at=? WHERE updated_at IS NULL", (utc_now(),))
        conn.execute("UPDATE vk_tokens SET updated_at=? WHERE updated_at IS NULL", (utc_now(),))

        migrate_legacy_user_identities(conn)
        conn.execute(f"PRAGMA user_version = {DB_SCHEMA_VERSION}")
        conn.commit()
        logger.info("SQLite schema is ready (version %s)", DB_SCHEMA_VERSION)
    except Exception:
        conn.rollback()
        logger.exception("Database migration failed; transaction rolled back")
        raise
    finally:
        conn.close()


init_db()


def validate_telegram_init_data(raw_init_data: str) -> Optional[Dict[str, Any]]:
    """Validate Telegram Mini App initData using the bot-token HMAC scheme."""
    if not BOT_TOKEN or not raw_init_data:
        return None

    try:
        pairs = parse_qsl(raw_init_data, keep_blank_values=True, strict_parsing=True)
        data = {}
        for key, value in pairs:
            if key in data:  # Reject ambiguous duplicate fields.
                return None
            data[key] = value

        received_hash = data.pop("hash", None)
        # For bot-token validation, the data-check-string contains all fields
        # except `hash`, including any optional fields added by Telegram.
        if not received_hash:
            return None

        auth_date_raw = data.get("auth_date")
        if not auth_date_raw or not auth_date_raw.isdigit():
            return None
        auth_date = int(auth_date_raw)
        now = int(time.time())
        if auth_date > now + 60 or now - auth_date > INIT_DATA_MAX_AGE_SECONDS:
            return None

        check_string = "\n".join(f"{key}={value}" for key, value in sorted(data.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
        calculated_hash = hmac.new(
            secret_key, check_string.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(calculated_hash, received_hash):
            return None

        user_raw = data.get("user")
        if not user_raw:
            return None
        user = json.loads(user_raw)
        if not isinstance(user, dict) or not user.get("id"):
            return None
        return user
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def require_telegram_user(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        raw_init_data = request.headers.get("X-Telegram-Init-Data", "")
        user = validate_telegram_init_data(raw_init_data)
        if not user:
            return jsonify({"status": "error", "code": "UNAUTHORIZED", "message": "Откройте приложение через Telegram"}), 401

        g.telegram_user = user
        g.telegram_user_id = str(user["id"])
        try:
            with db_session() as conn:
                ensure_user_identity(conn, g.telegram_user_id)
        except sqlite3.Error:
            logger.exception("Could not register Telegram user")
            return jsonify({"status": "error", "message": "Ошибка базы данных"}), 500

        return func(*args, **kwargs)

    return wrapper


# Catalog metadata stays in its own SQLite file. Linked personal audio rows receive
# a narrowly scoped metadata sync; their Telegram file references remain in backups.db.
CATALOG_DB_PATH = Path(str(_setting("FX_CATALOG_DB_PATH") or (BASE_DIR / "data" / "catalog.db")))
app.register_blueprint(create_catalog_admin_blueprint(
    require_telegram_user=require_telegram_user,
    admin_ids_provider=lambda: parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", "")),
    database_path=CATALOG_DB_PATH,
))

def _catalog_admin_is_allowed(telegram_id: str) -> bool:
    return str(telegram_id) in parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", ""))


@app.get("/api/catalog/admin/tracks/<public_id>/preview-url")
@require_telegram_user
def create_catalog_track_preview_url(public_id: str):
    """Return a short-lived URL for an admin-only catalog audio preview."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к управлению каталогом"}), 403

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as conn:
            track = conn.execute(
                "SELECT id FROM tracks WHERE public_id=?", (public_id,)
            ).fetchone()
            if not track:
                return jsonify({"status": "error", "message": "Трек не найден"}), 404

            source = conn.execute(
                """SELECT id, source_type, source_url, telegram_file_id, mime_type,
                          availability_status, provider
                   FROM audio_sources
                   WHERE track_id=? AND availability_status IN ('available','unknown')
                   ORDER BY CASE availability_status WHEN 'available' THEN 0 ELSE 1 END,
                            CASE WHEN provider='FX Personal Media' THEN 0 ELSE 1 END,
                            CASE source_type WHEN 'telegram' THEN 0 ELSE 1 END,
                            id
                   LIMIT 1""",
                (int(track["id"]),),
            ).fetchone()

        if not source:
            return jsonify({
                "status": "error",
                "message": "Для этого трека пока не привязан аудиоисточник",
            }), 404

        source_url = str(source["source_url"] or "").strip()
        parsed_source_url = urlparse(source_url) if source_url else None
        if parsed_source_url and parsed_source_url.scheme == "https" and parsed_source_url.netloc:
            return jsonify({
                "status": "ok",
                "url": source_url,
                "direct": True,
                "provider": source["provider"] or source["source_type"],
            })

        file_id = str(source["telegram_file_id"] or "").strip()
        if source["source_type"] == "telegram" and file_id:
            token = catalog_preview_signer.dumps({
                "source_id": int(source["id"]),
                "telegram_id": str(g.telegram_user_id),
            })
            stream_url = (
                request.host_url.rstrip("/")
                + "/api/catalog/preview/"
                + str(int(source["id"]))
                + "?token="
                + token
            )
            return jsonify({
                "status": "ok",
                "url": stream_url,
                "direct": False,
                "provider": "Telegram",
            })

        return jsonify({
            "status": "error",
            "message": "Источник найден, но пока не поддерживает предпрослушивание",
        }), 404
    except Exception:
        logger.exception("Catalog preview URL creation failed")
        return jsonify({"status": "error", "message": "Не удалось подготовить предпрослушивание"}), 500


@app.route("/api/catalog/preview/<int:source_id>", methods=["GET", "HEAD"])
def stream_catalog_preview(source_id: int):
    """Stream a catalog Telegram source through a short-lived signed admin URL."""
    token = request.args.get("token", "")
    try:
        payload = catalog_preview_signer.loads(
            token, max_age=CATALOG_PREVIEW_TOKEN_MAX_AGE_SECONDS
        )
        telegram_id = str(payload.get("telegram_id") or "")
        token_source_id = int(payload.get("source_id", -1))
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return jsonify({"status": "error", "message": "Ссылка предпрослушивания недействительна или устарела"}), 403

    if token_source_id != int(source_id) or not _catalog_admin_is_allowed(telegram_id):
        return jsonify({"status": "error", "message": "Нет доступа к предпрослушиванию"}), 403
    if not BOT_TOKEN:
        return jsonify({"status": "error", "message": "На сервере не настроен Telegram Bot API"}), 503

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as conn:
            source = conn.execute(
                """SELECT telegram_file_id, mime_type
                   FROM audio_sources
                   WHERE id=? AND source_type='telegram'""",
                (int(source_id),),
            ).fetchone()
        if not source or not source["telegram_file_id"]:
            return "File not found", 404

        file_path = fetch_tg_file_path(str(source["telegram_file_id"]))
        if not file_path:
            return jsonify({"status": "error", "message": "Telegram не смог предоставить файл"}), 502

        range_header = request.headers.get("Range")
        upstream_headers = {"Range": range_header} if range_header else {}
        upstream = telegram_file_request(
            f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}",
            headers=upstream_headers,
            stream=request.method != "HEAD",
            is_head=request.method == "HEAD",
            timeout=(8, 90 if request.method != "HEAD" else 30),
        )
        if upstream.status_code not in (200, 206, 416):
            status_code = upstream.status_code
            upstream.close()
            logger.warning("Catalog Telegram preview returned HTTP %s for source_id=%s", status_code, source_id)
            return jsonify({"status": "error", "message": "Не удалось получить аудиофайл из Telegram"}), 502

        return _forward_file_response(
            upstream,
            str(source["mime_type"] or "audio/mpeg"),
            is_head=request.method == "HEAD",
        )
    except requests.RequestException as exc:
        logger.warning("Catalog Telegram preview failed (%s)", type(exc).__name__)
        return jsonify({"status": "error", "message": "Ошибка связи с Telegram при загрузке предпрослушивания"}), 502
    except Exception:
        logger.exception("Catalog preview streaming failed")
        return jsonify({"status": "error", "message": "Не удалось воспроизвести трек из каталога"}), 500






def _catalog_personal_media_reference(media_id: int) -> str:
    return "fx-tg-media:{}".format(int(media_id))


def _catalog_admin_media_matches(catalog_conn, title: str, artist: str):
    """Build conservative suggestions without mutating or auto-merging catalog rows."""
    rows = catalog_conn.execute(
        """SELECT t.public_id, t.title,
                  (SELECT a.name
                     FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                    WHERE ta.track_id=t.id AND ta.role='primary'
                    ORDER BY ta.position, a.name COLLATE NOCASE LIMIT 1) AS primary_artist,
                  (SELECT group_concat(a.name, ', ')
                     FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                    WHERE ta.track_id=t.id) AS artist_names
             FROM tracks t"""
    ).fetchall()
    return find_catalog_matches(title, artist, [dict(row) for row in rows])


def _personal_media_cover_url(media_row, telegram_id: str):
    media_id = int(media_row["id"])
    embedded_path = _embedded_media_cover_path(media_id)
    if embedded_path or media_row["thumb_file_id"] or media_row["thumb_file_path"]:
        token = _stream_token("cover", media_id, telegram_id)
        return request.url_root.rstrip("/") + "/api/media-cover/{}?token={}".format(media_id, token)
    return _valid_external_cover(media_row["cover_url"])


def _save_embedded_media_cover(media_id: int, artwork: Dict[str, Any]) -> Optional[Path]:
    data = artwork.get("data") if isinstance(artwork, dict) else None
    extension = str(artwork.get("extension") or "") if isinstance(artwork, dict) else ""
    if not isinstance(data, bytes) or not data or extension not in {"jpg", "png", "webp", "gif", "bmp"}:
        return None

    folder = BASE_DIR / "data" / "media_covers"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "{}.{}".format(int(media_id), extension)
    temporary = folder / ".{}.{}.tmp".format(int(media_id), uuid.uuid4().hex)
    try:
        temporary.write_bytes(data)
        os.replace(str(temporary), str(target))
        for other_extension in {"jpg", "png", "webp", "gif", "bmp"} - {extension}:
            old_file = folder / "{}.{}".format(int(media_id), other_extension)
            try:
                old_file.unlink()
            except FileNotFoundError:
                pass
        return target
    except OSError:
        logger.exception("Could not cache embedded artwork for media %s", media_id)
        try:
            temporary.unlink()
        except OSError:
            pass
        return None


def _download_personal_audio_for_artwork(media_id: int, telegram_id: str) -> Optional[bytes]:
    """Download only the already-accepted Telegram audio size, without logging its tokenized URL."""
    file_id, file_path = _get_or_refresh_file_path(media_id, telegram_id)
    if not file_id:
        return None

    for attempt in range(2):
        if not file_path:
            file_path = fetch_tg_file_path(file_id)
        if not file_path:
            return None
        url = "https://api.telegram.org/file/bot{}/{}".format(BOT_TOKEN, file_path)
        upstream = None
        try:
            upstream = telegram_file_request(
                url,
                timeout=(8, 45),
                stream=True,
                max_attempts=1,
            )
            if upstream.status_code in (400, 401, 403, 404) and attempt == 0:
                upstream.close()
                file_path = fetch_tg_file_path(file_id)
                if file_path:
                    with db_session() as conn:
                        conn.execute("UPDATE tg_media SET file_path=? WHERE id=?", (file_path, media_id))
                continue
            if upstream.status_code != 200:
                return None

            content_length = upstream.headers.get("Content-Length")
            if content_length:
                try:
                    if int(content_length) > 20 * 1024 * 1024:
                        return None
                except ValueError:
                    pass

            chunks = bytearray()
            for chunk in upstream.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                chunks.extend(chunk)
                if len(chunks) > 20 * 1024 * 1024:
                    return None
            return bytes(chunks)
        except requests.RequestException as exc:
            logger.warning("Telegram audio download for embedded artwork failed (%s)", type(exc).__name__)
            return None
        finally:
            if upstream is not None:
                upstream.close()
    return None


def _cover_lookup_recent(checked_at: Optional[str], status: Optional[str]) -> bool:
    if not checked_at:
        return False
    try:
        checked = datetime.fromisoformat(checked_at)
        if checked.tzinfo is None:
            checked = checked.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - checked.astimezone(timezone.utc)).total_seconds()
    except (TypeError, ValueError):
        return False
    ttl = COVER_NOT_FOUND_TTL_SECONDS if status == "not_found" else COVER_ERROR_RETRY_SECONDS
    return age < ttl


@app.route("/api/media-cover-large/<int:media_id>", methods=["GET"])
@require_telegram_user
def resolve_large_media_cover(media_id: int):
    """Resolve and cache a high-resolution external cover only when full player opens."""
    try:
        with db_session() as conn:
            row = conn.execute(
                """SELECT user_id, media_type, title, artist, file_id, file_path,
                          cover_url, cover_source, cover_checked_at, cover_lookup_status,
                          cover_embedded_checked_at
                   FROM tg_media WHERE id=?""",
                (media_id,),
            ).fetchone()
        if not row or not _media_owner_matches(row, g.telegram_user_id):
            return jsonify({"status": "error", "message": "Запись не найдена"}), 404

        existing_cover = _valid_external_cover(row["cover_url"])
        if existing_cover:
            return jsonify({
                "status": "ok", "cover_large": existing_cover,
                "source": row["cover_source"], "cached": True,
            })

        if row["media_type"] != "tg_audio":
            return jsonify({"status": "ok", "cover_large": None, "cached": True})

        embedded_path = _embedded_media_cover_path(media_id)
        if embedded_path:
            token = _stream_token("cover", media_id, g.telegram_user_id)
            embedded_url = request.url_root.rstrip("/") + "/api/media-cover/{}?token={}".format(media_id, token)
            return jsonify({
                "status": "ok", "cover_large": embedded_url,
                "source": "embedded", "cached": True,
            })

        # Read embedded artwork once per media row. If Mutagen is not installed,
        # skip this step without recording a failed attempt so it can work after installation.
        embedded_checked = bool(row["cover_embedded_checked_at"])
        if MutagenFile is not None and not embedded_checked:
            audio_bytes = _download_personal_audio_for_artwork(media_id, g.telegram_user_id)
            if audio_bytes:
                artwork = extract_embedded_cover(audio_bytes)
                if artwork:
                    saved_path = _save_embedded_media_cover(media_id, artwork)
                    if saved_path:
                        with db_session() as conn:
                            conn.execute(
                                """UPDATE tg_media
                                   SET cover_embedded_checked_at=?, cover_source='embedded'
                                   WHERE id=?""",
                                (utc_now(), media_id),
                            )
                        token = _stream_token("cover", media_id, g.telegram_user_id)
                        embedded_url = request.url_root.rstrip("/") + "/api/media-cover/{}?token={}".format(media_id, token)
                        return jsonify({
                            "status": "ok", "cover_large": embedded_url,
                            "source": "embedded", "cached": False,
                        })

                with db_session() as conn:
                    conn.execute(
                        "UPDATE tg_media SET cover_embedded_checked_at=? WHERE id=?",
                        (utc_now(), media_id),
                    )

        if _cover_lookup_recent(row["cover_checked_at"], row["cover_lookup_status"]):
            return jsonify({
                "status": "ok", "cover_large": None,
                "cached": True, "lookup_status": row["cover_lookup_status"],
            })

        cover_url, source, provider_responded = _find_large_cover(row["title"] or "", row["artist"] or "")
        status = "found" if cover_url else ("not_found" if provider_responded else "error")
        with db_session() as conn:
            conn.execute(
                """UPDATE tg_media
                   SET cover_url=?, cover_source=?, cover_checked_at=?, cover_lookup_status=?
                   WHERE id=?""",
                (cover_url, source, utc_now(), status, media_id),
            )
        return jsonify({
            "status": "ok", "cover_large": cover_url,
            "source": source, "cached": False, "lookup_status": status,
        })
    except sqlite3.Error:
        logger.exception("Large-cover lookup database operation failed for media %s", media_id)
        return jsonify({"status": "error", "message": "Ошибка базы данных"}), 500


@app.route("/api/tg_media/<user_id>", methods=["GET"])
@require_telegram_user
def get_tg_media(user_id: str):
    if not ensure_requested_user_matches(user_id):
        return jsonify({"status": "error", "code": "USER_MISMATCH", "message": "ID пользователя не совпадает"}), 403

    keys = sorted(expected_legacy_user_ids(g.telegram_user_id))
    placeholders = ",".join("?" for _ in keys)
    try:
        with db_session() as conn:
            rows = conn.execute(
                f"""SELECT id, media_type, title, artist, file_id, file_path,
                           cover_url, thumb_file_id, thumb_file_path, cover_source
                    FROM tg_media WHERE user_id IN ({placeholders}) ORDER BY id DESC""",
                keys,
            ).fetchall()
    except sqlite3.Error:
        logger.exception("Telegram media list failed for user %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось получить медиатеку"}), 500

    # Overlay canonical catalog metadata only for personal media rows
    # explicitly linked by the admin. Audio files remain in tg_media.
    catalog_metadata_by_media = {}
    personal_media_prefix = "fx-tg-media:"
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            linked_rows = catalog_conn.execute(
                """SELECT s.external_source_id, t.public_id, t.title, t.duration_ms,
                          (SELECT group_concat(artist_name, ', ')
                             FROM (
                                 SELECT a.name AS artist_name
                                   FROM track_artists ta
                                   JOIN artists a ON a.id=ta.artist_id
                                  WHERE ta.track_id=t.id
                                  ORDER BY CASE WHEN ta.role='primary' THEN 0 ELSE 1 END,
                                           ta.position, a.name COLLATE NOCASE
                             )) AS artist_names,
                          (SELECT aa.source_url
                             FROM track_artworks ta
                             JOIN artwork_assets aa ON aa.id=ta.artwork_id
                            WHERE ta.track_id=t.id
                            ORDER BY ta.is_primary DESC, ta.position, ta.artwork_id DESC
                            LIMIT 1) AS artwork_url
                   FROM audio_sources s
                   JOIN tracks t ON t.id=s.track_id
                   WHERE s.provider='FX Personal Media'
                     AND s.external_source_id LIKE ?""",
                (personal_media_prefix + "%",),
            ).fetchall()

        for linked in linked_rows:
            reference = str(linked["external_source_id"] or "")
            if not reference.startswith(personal_media_prefix):
                continue
            try:
                linked_media_id = int(reference[len(personal_media_prefix):])
            except (TypeError, ValueError):
                continue
            catalog_metadata_by_media[linked_media_id] = dict(linked)
    except Exception:
        logger.exception("Could not load catalog metadata overlays for personal media")

    # Merge canonical catalog metadata back into the exact personal audio row.
    # This updates metadata only; Telegram file IDs, paths, thumbnails and media rows stay untouched.
    try:
        with db_session() as legacy_conn:
            for media_id, metadata in catalog_metadata_by_media.items():
                catalog_title = str(metadata.get("title") or "").strip()
                catalog_artist = str(metadata.get("artist_names") or "").strip()
                catalog_artwork = _valid_external_cover(metadata.get("artwork_url")) or ""
                if not (catalog_title or catalog_artist or catalog_artwork):
                    continue

                legacy_conn.execute(
                    """UPDATE tg_media
                       SET title=CASE WHEN ? <> '' THEN ? ELSE title END,
                           artist=CASE WHEN ? <> '' THEN ? ELSE artist END,
                           cover_url=CASE WHEN ? <> '' THEN ? ELSE cover_url END,
                           cover_source=CASE WHEN ? <> '' THEN 'catalog' ELSE cover_source END
                       WHERE id=? AND user_id IN ({}) AND media_type='tg_audio'
                         AND (
                             (? <> '' AND COALESCE(title,'') <> ?)
                             OR (? <> '' AND COALESCE(artist,'') <> ?)
                             OR (? <> '' AND COALESCE(cover_url,'') <> ?)
                             OR (? <> '' AND COALESCE(cover_source,'') <> 'catalog')
                         )""".format(placeholders),
                    (
                        catalog_title, catalog_title,
                        catalog_artist, catalog_artist,
                        catalog_artwork, catalog_artwork,
                        catalog_artwork,
                        media_id, *keys,
                        catalog_title, catalog_title,
                        catalog_artist, catalog_artist,
                        catalog_artwork, catalog_artwork,
                        catalog_artwork,
                    ),
                )
    except Exception:
        logger.exception("Could not sync catalog metadata into personal media for user %s",
                         g.telegram_user_id)

    base_url = request.url_root.rstrip("/")
    items = []
    for row in rows:
        media_id = int(row["id"])
        cover_token = _stream_token("cover", media_id, g.telegram_user_id)
        gateway_stream_url = _media_gateway_stream_url(
            media_id,
            g.telegram_user_id,
            row["file_id"],
            row["file_path"],
            row["media_type"],
        )
        if gateway_stream_url:
            stream_url = gateway_stream_url
        else:
            stream_token = _stream_token("stream", media_id, g.telegram_user_id)
            stream_url = f"{base_url}/api/stream/{media_id}?token={stream_token}"
        embedded_path = _embedded_media_cover_path(media_id)
        embedded_cover_url = (
            f"{base_url}/api/media-cover/{media_id}?token={cover_token}"
            if embedded_path else None
        )
        cover_small = None
        if embedded_cover_url:
            cover_small = embedded_cover_url
        elif row["thumb_file_id"] or row["thumb_file_path"]:
            cover_small = f"{base_url}/api/media-cover/{media_id}?token={cover_token}"
        else:
            # Older records without a Telegram thumbnail keep their saved external cover.
            cover_small = _valid_external_cover(row["cover_url"])
        cover_large = _valid_external_cover(row["cover_url"]) or embedded_cover_url

        catalog_metadata = catalog_metadata_by_media.get(media_id)
        catalog_cover_used = False
        display_title = row["title"]
        display_artist = row["artist"]
        display_duration = None
        catalog_track_public_id = None
        if catalog_metadata:
            if catalog_metadata.get("title"):
                display_title = catalog_metadata["title"]
            if catalog_metadata.get("artist_names"):
                display_artist = catalog_metadata["artist_names"]
            if catalog_metadata.get("duration_ms") is not None:
                display_duration = max(0, int(catalog_metadata["duration_ms"])) / 1000
            catalog_artwork = _valid_external_cover(catalog_metadata.get("artwork_url"))
            if catalog_artwork:
                cover_small = catalog_artwork
                cover_large = catalog_artwork
                catalog_cover_used = True
            catalog_track_public_id = catalog_metadata.get("public_id")

        items.append({
            "id": media_id,
            "type": row["media_type"],
            "title": display_title,
            "artist": display_artist,
            "duration": display_duration,
            "catalog_track_public_id": catalog_track_public_id,
            "file_id": row["file_id"],  # Legacy field; not used in stream URLs.
            "cover": cover_small,  # Backward-compatible small-cover field.
            "cover_small": cover_small,
            "cover_large": cover_large,
            "cover_source": "catalog" if catalog_cover_used else ("embedded" if embedded_path else row["cover_source"]),
            "stream_url": stream_url,
        })

    return jsonify({"status": "ok", "items": items})


@app.route("/api/tg_media/<user_id>/<int:media_id>", methods=["DELETE"])
@require_telegram_user
def delete_tg_media(user_id: str, media_id: int):
    """Delete one exact media row from the authenticated user's personal library."""
    if not ensure_requested_user_matches(user_id):
        return jsonify({"status": "error", "code": "USER_MISMATCH",
                        "message": "ID пользователя не совпадает"}), 403

    try:
        with db_session() as conn:
            deleted = delete_personal_tg_media(
                conn, media_id, expected_legacy_user_ids(g.telegram_user_id)
            )
    except sqlite3.Error:
        logger.exception("Telegram media deletion failed for user %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось удалить трек"}), 500

    if not deleted:
        return jsonify({"status": "error", "code": "MEDIA_NOT_FOUND",
                        "message": "Трек не найден в вашей медиатеке"}), 404

    return jsonify({"status": "ok", "deleted_id": media_id})


def _get_or_refresh_file_path(media_id: int, telegram_id: str):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM tg_media WHERE id=?", (media_id,)).fetchone()
        if not row or not _media_owner_matches(row, telegram_id):
            return None, None
        file_id = row["file_id"]
        file_path = row["file_path"]

    if not file_path:
        file_path = fetch_tg_file_path(file_id)
        if file_path:
            with db_session() as conn:
                conn.execute("UPDATE tg_media SET file_path=? WHERE id=?", (file_path, media_id))
    return file_id, file_path


def _proxy_telegram_file(media_id: int, telegram_id: str, *, is_head: bool = False):
    stream_started_at = time.monotonic()
    file_id, file_path = _get_or_refresh_file_path(media_id, telegram_id)
    if not file_id:
        return None, ("File not found", 404)
    if not file_path:
        return None, ("Telegram file path unavailable", 502)

    range_header = request.headers.get("Range")

    def make_request(path: str):
        url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{path}"
        headers = {}
        if range_header:
            headers["Range"] = range_header
        return telegram_file_request(
            url,
            headers=headers,
            stream=not is_head,
            is_head=is_head,
            timeout=(8, 90 if not is_head else 30),
        )

    try:
        upstream = make_request(file_path)
        # Telegram file URLs are time-limited. Refresh once if an old path fails.
        if upstream.status_code in (400, 401, 403, 404):
            upstream.close()
            refreshed_path = fetch_tg_file_path(file_id)
            if refreshed_path:
                with db_session() as conn:
                    conn.execute("UPDATE tg_media SET file_path=? WHERE id=?", (refreshed_path, media_id))
                upstream = make_request(refreshed_path)
        if upstream.status_code not in (200, 206, 416):
            status = upstream.status_code
            upstream.close()
            logger.warning("Telegram file server returned HTTP %s for media_id=%s", status, media_id)
            return None, ("Unable to retrieve Telegram media", 502)
        upstream._fx_stream_started_at = stream_started_at
        upstream._fx_headers_at = time.monotonic()
        open_ms = int((upstream._fx_headers_at - stream_started_at) * 1000)
        logger.info(
            "Telegram stream headers media_id=%s status=%s open_ms=%s range=%s",
            media_id, upstream.status_code, open_ms, bool(range_header)
        )
        return upstream, None
    except requests.RequestException as exc:
        # Do not log request tracebacks here: the upstream URL contains BOT_TOKEN.
        logger.warning("Telegram media streaming request failed (%s)", type(exc).__name__)
        return None, ("Telegram media is temporarily unavailable", 502)


def _forward_file_response(upstream, media_type: str, *, is_head: bool = False, media_id: Optional[int] = None):
    headers = {
        "Accept-Ranges": upstream.headers.get("Accept-Ranges", "bytes"),
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }
    for name in ("Content-Length", "Content-Range"):
        if upstream.headers.get(name):
            headers[name] = upstream.headers[name]

    started_at = getattr(upstream, "_fx_stream_started_at", None)
    headers_at = getattr(upstream, "_fx_headers_at", None)
    if started_at is not None and headers_at is not None:
        open_ms = max(0, int((headers_at - started_at) * 1000))
        headers["Server-Timing"] = "telegram;dur={}".format(open_ms)

    content_type = upstream.headers.get("Content-Type")
    if content_type and content_type.startswith(("audio/", "video/", "image/")):
        headers["Content-Type"] = content_type
    elif media_type == "tg_video":
        headers["Content-Type"] = "video/mp4"
    elif media_type == "image":
        headers["Content-Type"] = "image/jpeg"
    else:
        headers["Content-Type"] = "audio/mpeg"

    if is_head:
        status = upstream.status_code
        upstream.close()
        return Response(status=status, headers=headers)

    def generate():
        first_chunk_seen = False
        try:
            for chunk in upstream.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                if not first_chunk_seen:
                    first_chunk_seen = True
                    if started_at is not None and headers_at is not None:
                        first_chunk_ms = int((time.monotonic() - started_at) * 1000)
                        after_headers_ms = int((time.monotonic() - headers_at) * 1000)
                        logger.info(
                            "Telegram stream first_chunk media_id=%s total_ms=%s after_headers_ms=%s first_chunk_bytes=%s",
                            media_id, first_chunk_ms, after_headers_ms, len(chunk)
                        )
                yield chunk
            if not first_chunk_seen:
                logger.warning("Telegram stream ended without body media_id=%s status=%s", media_id, upstream.status_code)
        except requests.RequestException as exc:
            logger.warning("Telegram media stream interrupted media_id=%s (%s)", media_id, type(exc).__name__)
        finally:
            upstream.close()

    return Response(
        stream_with_context(generate()),
        status=upstream.status_code,
        headers=headers,
        direct_passthrough=True,
    )

@app.route("/api/stream/<int:media_id>", methods=["GET", "HEAD"])
def stream_tg_media(media_id: int):
    telegram_id = _verify_stream_token(request.args.get("token", ""), "stream", media_id)
    if not telegram_id:
        return jsonify({"status": "error", "message": "Ссылка воспроизведения истекла или недействительна"}), 403

    with db_session() as conn:
        row = conn.execute("SELECT media_type FROM tg_media WHERE id=?", (media_id,)).fetchone()
        if not row:
            return "File not found", 404
        media_type = row["media_type"]

    upstream, error = _proxy_telegram_file(media_id, telegram_id, is_head=(request.method == "HEAD"))
    if error:
        return error
    return _forward_file_response(upstream, media_type, is_head=(request.method == "HEAD"), media_id=media_id)


@app.route("/api/media-cover/<int:media_id>", methods=["GET"])
def stream_tg_cover(media_id: int):
    telegram_id = _verify_stream_token(request.args.get("token", ""), "cover", media_id)
    if not telegram_id:
        return jsonify({"status": "error", "message": "Ссылка обложки истекла или недействительна"}), 403

    with db_session() as conn:
        row = conn.execute(
            "SELECT user_id, thumb_file_id, thumb_file_path FROM tg_media WHERE id=?", (media_id,)
        ).fetchone()
    if not row or not _media_owner_matches(row, telegram_id):
        return "Not found", 404

    embedded_path = _embedded_media_cover_path(media_id)
    if embedded_path:
        mime_by_extension = {
            ".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
            ".gif": "image/gif", ".bmp": "image/bmp",
        }
        try:
            response = send_file(
                str(embedded_path),
                mimetype=mime_by_extension.get(embedded_path.suffix.lower(), "application/octet-stream"),
                conditional=True,
                max_age=3600,
            )
            response.headers["Cache-Control"] = "private, max-age=3600"
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response
        except OSError:
            logger.exception("Could not stream cached embedded artwork for media %s", media_id)
            return "Cover unavailable", 500

    thumb_file_id = row["thumb_file_id"]
    thumb_path = row["thumb_file_path"]
    if thumb_file_id and not thumb_path:
        thumb_path = fetch_tg_file_path(thumb_file_id)
        if thumb_path:
            with db_session() as conn:
                conn.execute("UPDATE tg_media SET thumb_file_path=? WHERE id=?", (thumb_path, media_id))
    if not thumb_path:
        return "Not found", 404

    try:
        url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{thumb_path}"
        upstream = telegram_file_request(url, timeout=(8, 45), stream=True)
        if upstream.status_code != 200:
            upstream.close()
            return "Cover unavailable", 502
        return _forward_file_response(upstream, "image/jpeg", media_id=media_id)
    except requests.RequestException as exc:
        logger.warning("Telegram thumbnail streaming failed (%s)", type(exc).__name__)
        return "Cover unavailable", 502


@app.route("/api/vk_callback", methods=["GET", "POST"])
def vk_callback():
    # Kept for compatibility with the current VK auth flow. The callback does
    # not persist credentials; /api/vk_token does that after Mini App auth.
    return """<!DOCTYPE html><html><head><meta charset='utf-8'><title>Вход выполнен</title></head>
    <body style='background:#121212;color:#fff;text-align:center;padding-top:50px;font-family:sans-serif;'>
    <h2>✅ Ответ получен</h2><p>Можно вернуться в приложение.</p>
    <script>if(window.opener){window.opener.postMessage({type:'VK_AUTH_CODE'}, '*');window.close();}</script>
    </body></html>"""


@app.route("/api/vk_token", methods=["POST"])
@require_telegram_user
def save_vk_token():
    req_data = request.get_json(silent=True) or {}
    tg_id = str(req_data.get("tg_id") or g.telegram_user_id)
    vk_token = req_data.get("vk_token")
    vk_user_id = req_data.get("vk_user_id")
    if tg_id != g.telegram_user_id or not vk_token:
        return jsonify({"status": "error", "message": "Нет данных или ID не совпадает"}), 400

    try:
        with db_session() as conn:
            internal_id = ensure_user_identity(conn, tg_id)
            if vk_user_id:
                existing = conn.execute(
                    "SELECT user_id FROM user_identities WHERE provider='vk' AND provider_user_id=?",
                    (str(vk_user_id),),
                ).fetchone()
                if existing and existing["user_id"] != internal_id:
                    return jsonify({"status": "error", "code": "VK_ALREADY_LINKED", "message": "Этот VK ID уже привязан к другому аккаунту"}), 409
                conn.execute(
                    "DELETE FROM user_identities WHERE user_id=? AND provider='vk' AND provider_user_id!=?",
                    (internal_id, str(vk_user_id)),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO user_identities (provider, provider_user_id, user_id, created_at) VALUES ('vk', ?, ?, ?)",
                    (str(vk_user_id), internal_id, utc_now()),
                )
            conn.execute(
                """INSERT INTO vk_tokens (tg_id, vk_token, vk_user_id, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(tg_id) DO UPDATE SET vk_token=excluded.vk_token,
                   vk_user_id=excluded.vk_user_id, updated_at=excluded.updated_at""",
                (tg_id, vk_token, vk_user_id, utc_now()),
            )
    except sqlite3.Error:
        logger.exception("VK token save failed")
        return jsonify({"status": "error", "message": "Не удалось сохранить VK-токен"}), 500
    return jsonify({"status": "ok", "message": "Токен сохранен"})


@app.route("/tg_webhook", methods=["POST"])
def tg_webhook():
    if TELEGRAM_WEBHOOK_SECRET:
        supplied_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(supplied_secret, TELEGRAM_WEBHOOK_SECRET):
            return jsonify({"ok": False, "description": "Forbidden"}), 403
    else:
        logger.warning("TELEGRAM_WEBHOOK_SECRET is not configured; webhook requests are not authenticated")

    update = request.get_json(silent=True) or {}
    msg = update.get("message") or update.get("channel_post")
    if not msg:
        return jsonify({"ok": True})

    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    sender = msg.get("from") or {}
    user_id = str(sender.get("id") or chat_id or "")
    if not chat_id or not user_id:
        return jsonify({"ok": True})

    # Opportunistically retry one older queued reply on the next incoming
    # Telegram update; this avoids requiring a permanently running worker.
    try:
        process_pending_telegram_outbox(limit=1, force=False)
    except sqlite3.Error:
        logger.exception("Telegram outbox recovery check failed")

    caption = (msg.get("caption") or "").strip()
    if msg.get("text"):
        send_tg_msg(chat_id, "👋 Бот на связи! Отправь мне аудио или видео, чтобы добавить в плеер.")
        return jsonify({"ok": True})

    media_type = None
    file_id = None
    file_size = 0
    title = ""
    artist = "Telegram"

    if msg.get("audio"):
        item = msg["audio"]
        media_type = "tg_audio"
        file_id = item.get("file_id")
        file_size = item.get("file_size", 0) or 0
        title = item.get("title") or item.get("file_name") or caption or "Аудио из Telegram"
        artist = item.get("performer") or "Telegram"
    elif msg.get("video"):
        item = msg["video"]
        media_type = "tg_video"
        file_id = item.get("file_id")
        file_size = item.get("file_size", 0) or 0
        title = caption or item.get("file_name") or "Видео из Telegram"
        artist = "Видео ТГ"
    elif msg.get("document"):
        item = msg["document"]
        file_name = (item.get("file_name") or "").lower()
        file_id = item.get("file_id")
        file_size = item.get("file_size", 0) or 0
        if file_name.endswith(VIDEO_EXTS):
            media_type = "tg_video"
            title = caption or item.get("file_name") or "Видео из Telegram"
            artist = "Видео ТГ"
        elif file_name.endswith(AUDIO_EXTS):
            media_type = "tg_audio"
            title = caption or item.get("file_name") or "Аудио из Telegram"
            artist = "Telegram"

    if not media_type or not file_id:
        return jsonify({"ok": True})

    if file_size > 20 * 1024 * 1024:
        send_tg_msg(chat_id, "❌ Файл больше 20 МБ. Стандартный Telegram Bot API не позволяет скачать его через getFile.")
        return jsonify({"ok": True})

    media_obj = msg.get("audio") or msg.get("video") or msg.get("document") or {}
    thumb = media_obj.get("thumbnail") or media_obj.get("thumb") or {}
    thumb_file_id = thumb.get("file_id")
    thumb_file_path = fetch_tg_file_path(thumb_file_id, attempts=1) if thumb_file_id else None
    file_path = fetch_tg_file_path(file_id, attempts=1)

    try:
        with db_session() as conn:
            conn.execute(
                """INSERT INTO tg_media
                   (user_id, media_type, title, artist, file_id, file_path,
                    thumb_file_id, thumb_file_path, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, media_type, title, artist, file_id, file_path,
                 thumb_file_id, thumb_file_path, utc_now()),
            )
    except sqlite3.Error:
        logger.exception("Could not save incoming Telegram media")
        send_tg_msg(chat_id, "❌ Не удалось сохранить запись в медиатеку. Попробуй ещё раз.")
        return jsonify({"ok": True})

    icon = "🎬" if media_type == "tg_video" else "🎵"
    send_tg_msg(chat_id, f"{icon} Добавлено в медиатеку: {title}")
    return jsonify({"ok": True})


def send_tg_msg(chat_id: Any, text: str) -> None:
    """Persist every reply before attempting delivery, so proxy outages do not lose it."""
    try:
        outbox_id = enqueue_tg_msg(chat_id, text)
        if outbox_id is not None:
            process_pending_telegram_outbox(limit=1, force=True, only_id=outbox_id)
    except sqlite3.Error:
        logger.exception("Could not persist Telegram reply in outbox")


@app.route("/api/music_search", methods=["GET"])
def music_search():
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"status": "ok", "results": []})

    results = []
    seen = set()

    # 1. Apple iTunes Search API.
    try:
        response = requests.get(
            "https://itunes.apple.com/search",
            params={"term": query, "media": "music", "entity": "album", "limit": 6},
            proxies=HTTP_PROXIES,
            timeout=8,
        )
        response.raise_for_status()
        for item in response.json().get("results", []):
            title = item.get("collectionName") or item.get("trackName") or ""
            artist = item.get("artistName") or ""
            key = f"{artist.casefold()}|{title.casefold()}"
            if not title or key in seen:
                continue
            seen.add(key)
            results.append({
                "source": "iTunes",
                "title": title,
                "artist": artist,
                "year": (item.get("releaseDate") or "")[:4],
                "genre": item.get("primaryGenreName") or "",
                "cover": (item.get("artworkUrl100") or "").replace("100x100bb", "600x600bb"),
                "preview": item.get("previewUrl") or "",
            })
    except (requests.RequestException, ValueError, TypeError):
        logger.exception("iTunes search failed")

    # 2. Deezer album search.
    try:
        response = requests.get(
            "https://api.deezer.com/search/album",
            params={"q": query, "limit": 6},
            proxies=HTTP_PROXIES,
            timeout=8,
        )
        response.raise_for_status()
        for item in response.json().get("data", []):
            artist_obj = item.get("artist") or {}
            title = item.get("title") or ""
            artist = artist_obj.get("name") or ""
            key = f"{artist.casefold()}|{title.casefold()}"
            if not title or key in seen:
                continue
            seen.add(key)
            results.append({
                "source": "Deezer",
                "title": title,
                "artist": artist,
                "year": "",
                "genre": "",
                "cover": item.get("cover_xl") or item.get("cover_big") or item.get("cover_medium") or "",
                "preview": "",
            })
    except (requests.RequestException, ValueError, TypeError):
        logger.exception("Deezer search failed")

    # 3. MusicBrainz release groups; only call if the first sources were sparse.
    if len(results) < 4:
        try:
            response = requests.get(
                "https://musicbrainz.org/ws/2/release-group/",
                params={"query": query, "fmt": "json", "limit": 4},
                headers={"User-Agent": "FXMusicPlayer/2.1 (cute1world@pythonanywhere.com)"},
                proxies=HTTP_PROXIES,
                timeout=10,
            )
            response.raise_for_status()
            for group in response.json().get("release-groups", []):
                title = group.get("title") or ""
                credits = group.get("artist-credit") or []
                artist = ""
                if credits and isinstance(credits[0], dict):
                    artist = credits[0].get("name") or (credits[0].get("artist") or {}).get("name", "")
                key = f"{artist.casefold()}|{title.casefold()}"
                if not title or key in seen:
                    continue
                seen.add(key)
                mbid = group.get("id")
                tags = [tag.get("name") for tag in (group.get("tags") or [])[:3] if tag.get("name")]
                results.append({
                    "source": "MusicBrainz",
                    "title": title,
                    "artist": artist,
                    "year": (group.get("first-release-date") or "")[:4],
                    "genre": ", ".join(tags),
                    "cover": f"https://coverartarchive.org/release-group/{mbid}/front-500" if mbid else "",
                    "preview": "",
                })
        except (requests.RequestException, ValueError, TypeError):
            logger.exception("MusicBrainz search failed")

    return jsonify({"status": "ok", "results": results})


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"status": "error", "message": "Запрос слишком большой"}), 413


@app.errorhandler(500)
def internal_error(_error):
    logger.exception("Unhandled server error")
    return jsonify({"status": "error", "message": "Внутренняя ошибка сервера"}), 500


if __name__ == "__main__":
    # For local testing only. PythonAnywhere should load `app` via WSGI.
    app.run(debug=False)