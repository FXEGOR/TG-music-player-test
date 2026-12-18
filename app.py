# -*- coding: utf-8 -*-
"""FX Music Player test backend.

This version keeps the existing SQLite data and API payload format, while
adding Telegram WebApp authentication, safe stream URLs, and additive DB
migrations. Secrets should live in private_config.py or environment variables.
"""

from __future__ import annotations

import base64
import difflib
from io import BytesIO
import hashlib
import hmac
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
from zoneinfo import ZoneInfo
from functools import wraps
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple
from urllib.parse import parse_qsl, quote, urlparse

import requests
from flask import Flask, Response, g, jsonify, request, send_file, stream_with_context

from backend.catalog_admin import create_catalog_admin_blueprint, parse_admin_ids
from backend.catalog_db import connect_catalog_db
from backend.user_media import delete_personal_tg_media, hide_personal_tg_media
from backend.media_artwork import MutagenFile, extract_embedded_cover
from backend.catalog_indexer import MAX_INDEX_AUDIO_BYTES, extract_audio_metadata, group_release_candidates
from backend.catalog_index_builder import build_catalog_entities_from_metadata
from backend.catalog_personal_overrides import (
    load_personal_media_overrides,
    normalize_override_text,
    save_personal_media_override,
)
from backend.catalog_worker_auth import worker_token_is_valid
from backend.catalog_metadata_queue import (
    catalog_metadata_enrichment_status,
    enqueue_catalog_metadata_job,
)
from backend.catalog_index_queue import (
    catalog_indexer_status,
    claim_next_catalog_index_job,
    complete_catalog_index_job,
    enqueue_catalog_media,
    enqueue_catalog_media_page,
    enqueue_catalog_backfill_batch,
    fail_catalog_index_job,
    skip_catalog_index_job,
)
from backend.catalog_intake import find_catalog_matches
from backend.catalog_media_search import search_incoming_audio_rows
from backend.discovery_feed import (
    ensure_discovery_feed_schema, ingest_archive_channel_post,
    list_archive_discovery_tracks, get_archive_discovery_track,
)
from backend.catalog_public import (
    get_public_telegram_audio_source,
    get_public_track_audio_source,
    list_public_playable_tracks,
    search_public_tracks, 
)
from backend.catalog_public_entities import get_public_artist, get_public_release, list_public_artists, list_public_releases, lookup_public_collection_artists
from backend.telegram_intake import (
    find_user_media_duplicate,
    resolve_media_duration,
    telegram_reply_targets,
)
from backend.telegram_gateway import route_telegram_file_request
from backend.account_social import create_account_social_blueprint
from backend.telegram_oidc import (
    create_telegram_oidc_blueprint,
    ensure_telegram_oidc_schema,
    hash_auth_token,
)
from backend.youtube_channels import (
    channel_resource_to_collection_item,
    parse_youtube_channel_reference,
    playlist_items_to_videos,
    youtube_video_resource_to_item,
)
from backend.youtube_featured_channels import (
    create_featured_channel,
    get_featured_channel,
    list_featured_channels,
    normalize_channel_id,
    update_featured_channel,
)
from backend.youtube_recommended_videos import (
    create_recommended_video,
    delete_recommended_video,
    list_recommended_videos,
    normalize_video_id,
    parse_youtube_video_reference,
)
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
TELEGRAM_GATEWAY_URL = str(_setting("TELEGRAM_GATEWAY_URL", "") or "").strip().rstrip("/")
TELEGRAM_GATEWAY_SECRET = str(_setting("TELEGRAM_GATEWAY_SECRET", "") or "").strip()
YOUTUBE_API_KEY = str(_setting("YOUTUBE_API_KEY", "") or "").strip()
YOUTUBE_CACHE_DB_PATH = Path(str(
    _setting("FX_YOUTUBE_CACHE_DB_PATH")
    or (BASE_DIR / "data" / "youtube_cache.db")
))
TELEGRAM_OIDC_CLIENT_ID = str(_setting("TELEGRAM_OIDC_CLIENT_ID", "") or "").strip()
TELEGRAM_OIDC_CLIENT_SECRET = str(_setting("TELEGRAM_OIDC_CLIENT_SECRET", "") or "").strip()
TELEGRAM_OIDC_REDIRECT_URI = str(_setting(
    "TELEGRAM_OIDC_REDIRECT_URI",
    "https://cute1world.pythonanywhere.com/api/auth/telegram/callback",
) or "").strip()
TELEGRAM_OIDC_FRONTEND_URL = str(_setting(
    "TELEGRAM_OIDC_FRONTEND_URL",
    "https://fxegor.github.io/TG-music-player-test/",
) or "").strip()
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
app.config["MAX_CONTENT_LENGTH"] = MAX_INDEX_AUDIO_BYTES + (1024 * 1024)
CORS(
    app,
    resources={r"/api/.*": {"origins": CORS_ALLOWED_ORIGINS}},
    allow_headers=["Content-Type", "X-Telegram-Init-Data", "Authorization", "Range"],
    expose_headers=["Content-Length", "Content-Range", "Accept-Ranges", "Server-Timing"],
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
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

_telegram_gateway_url_parts = urlparse(TELEGRAM_GATEWAY_URL) if TELEGRAM_GATEWAY_URL else None
TELEGRAM_GATEWAY_ENABLED = bool(
    _telegram_gateway_url_parts
    and _telegram_gateway_url_parts.scheme == "https"
    and _telegram_gateway_url_parts.netloc
    and len(TELEGRAM_GATEWAY_SECRET) >= 32
)
if (TELEGRAM_GATEWAY_URL or TELEGRAM_GATEWAY_SECRET) and not TELEGRAM_GATEWAY_ENABLED:
    logger.warning("Telegram gateway settings are incomplete or invalid; using the existing Telegram connection")

VIDEO_EXTS = (".mp4", ".webm", ".mov", ".m4v")
AUDIO_EXTS = (".mp3", ".m4a", ".ogg", ".oga", ".wav", ".flac", ".aac")
INIT_DATA_MAX_AGE_SECONDS = 24 * 60 * 60
STREAM_TOKEN_MAX_AGE_SECONDS = 12 * 60 * 60
DB_SCHEMA_VERSION = 10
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
                created_at TEXT,
                library_hidden INTEGER NOT NULL DEFAULT 0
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
        add_column_if_missing(conn, "tg_media", "library_hidden", "library_hidden INTEGER NOT NULL DEFAULT 0")
        add_column_if_missing(conn, "tg_media", "cover_checked_at", "cover_checked_at TEXT")
        add_column_if_missing(conn, "tg_media", "cover_lookup_status", "cover_lookup_status TEXT")
        add_column_if_missing(conn, "tg_media", "cover_embedded_checked_at", "cover_embedded_checked_at TEXT")
        add_column_if_missing(conn, "tg_media", "file_unique_id", "file_unique_id TEXT")
        add_column_if_missing(conn, "tg_media", "file_name", "file_name TEXT")
        add_column_if_missing(conn, "tg_media", "mime_type", "mime_type TEXT")
        add_column_if_missing(conn, "tg_media", "duration_seconds", "duration_seconds INTEGER")
        add_column_if_missing(conn, "tg_media", "file_size_bytes", "file_size_bytes INTEGER")
        add_column_if_missing(conn, "tg_media", "source_chat_id", "source_chat_id TEXT")
        add_column_if_missing(conn, "tg_media", "source_chat_type", "source_chat_type TEXT")
        add_column_if_missing(conn, "tg_media", "source_chat_title", "source_chat_title TEXT")
        add_column_if_missing(conn, "tg_media", "source_message_id", "source_message_id TEXT")
        add_column_if_missing(conn, "tg_media", "source_user_id", "source_user_id TEXT")
        add_column_if_missing(conn, "tg_media", "source_username", "source_username TEXT")
        add_column_if_missing(conn, "tg_media", "source_display_name", "source_display_name TEXT")
        add_column_if_missing(conn, "tg_media", "telegram_update_id", "telegram_update_id TEXT")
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
        add_column_if_missing(conn, "telegram_outbox", "fallback_chat_id", "fallback_chat_id TEXT")
        add_column_if_missing(conn, "telegram_outbox", "reply_markup_json", "reply_markup_json TEXT")

        # Audio uploads stay pending until the uploader actively chooses how
        # to use the file. The callback is bound to the originating Telegram user.
        conn.execute(
            """CREATE TABLE IF NOT EXISTS telegram_upload_pending (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_user_id TEXT NOT NULL,
                chat_id TEXT NOT NULL,
                media_type TEXT NOT NULL DEFAULT 'tg_audio',
                title TEXT NOT NULL,
                artist TEXT NOT NULL,
                file_id TEXT NOT NULL,
                file_unique_id TEXT,
                file_name TEXT,
                mime_type TEXT,
                thumb_file_id TEXT,
                duration_seconds INTEGER,
                file_size_bytes INTEGER,
                source_chat_id TEXT NOT NULL,
                source_message_id TEXT NOT NULL,
                source_user_id TEXT NOT NULL,
                source_username TEXT,
                source_display_name TEXT,
                existing_media_id INTEGER,
                status TEXT NOT NULL DEFAULT 'awaiting_destination',
                destination_mode TEXT,
                playlist_options_json TEXT,
                media_id INTEGER,
                playlist_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_tg_upload_pending_source
               ON telegram_upload_pending(source_chat_id, source_message_id)"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_tg_upload_pending_owner_status
               ON telegram_upload_pending(telegram_user_id, status, id DESC)"""
        )

        # The three-way Telegram upload chooser is retired. Old pending uploads
        # are not silently imported; users can resend them to add them to Media.
        conn.execute(
            """UPDATE telegram_upload_pending
               SET status='cancelled', updated_at=?
               WHERE status IN ('awaiting_destination', 'awaiting_playlist')""",
            (utc_now(),),
        )
        conn.execute(
            """UPDATE telegram_outbox
               SET status='failed', last_error='LEGACY_UPLOAD_CHOOSER_DISABLED',
                   lease_until=NULL
               WHERE status IN ('pending', 'sending')
                 AND COALESCE(reply_markup_json, '') LIKE '%fxu|%'"""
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
        ensure_telegram_oidc_schema(conn)

        # Public FX identities are deliberately separate from Telegram IDs.
        add_column_if_missing(conn, "users", "public_id", "public_id TEXT")
        add_column_if_missing(conn, "users", "display_name", "display_name TEXT")
        add_column_if_missing(conn, "users", "telegram_username", "telegram_username TEXT")
        add_column_if_missing(conn, "users", "avatar_url", "avatar_url TEXT")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_public_id ON users(public_id) WHERE public_id IS NOT NULL AND public_id != ''"
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS fx_friendships (
                user_id TEXT NOT NULL,
                friend_user_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending', 'accepted')),
                requested_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, friend_user_id),
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (friend_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                CHECK(user_id != friend_user_id)
            )"""
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_fx_friendships_incoming ON fx_friendships(friend_user_id, status, requested_by)"
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS fx_user_posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                public_id TEXT NOT NULL UNIQUE,
                user_id TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_fx_user_posts_user_created ON fx_user_posts(user_id, id DESC)"
        )

        conn.execute("CREATE INDEX IF NOT EXISTS idx_tg_media_user_id ON tg_media(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tg_media_file_id ON tg_media(file_id)")
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_tg_media_owner_unique_file
               ON tg_media(user_id, media_type, file_unique_id)
               WHERE file_unique_id IS NOT NULL AND file_unique_id != ''"""
        )
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_tg_media_source_message
               ON tg_media(source_chat_id, source_message_id)
               WHERE source_chat_id IS NOT NULL AND source_chat_id != ''
                 AND source_message_id IS NOT NULL AND source_message_id != ''"""
        )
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

        if user:
            g.telegram_user = user
            g.telegram_user_id = str(user["id"])
            try:
                with db_session() as conn:
                    g.fx_user_id = ensure_user_identity(conn, g.telegram_user_id)
            except sqlite3.Error:
                logger.exception("Could not register Telegram Mini App user")
                return jsonify({"status": "error", "message": "Ошибка базы данных"}), 500
            return func(*args, **kwargs)

        authorization = str(request.headers.get("Authorization") or "")
        session_token = authorization[7:].strip() if authorization.startswith("Bearer ") else ""
        if not session_token or len(session_token) > 256:
            return jsonify({
                "status": "error",
                "code": "UNAUTHORIZED",
                "message": "Войди через Telegram или открой приложение через кнопку Menu в боте.",
            }), 401

        try:
            with db_session() as conn:
                row = conn.execute(
                    """SELECT user_id, telegram_user_id, user_data, expires_at, last_used_at
                       FROM auth_sessions
                       WHERE token_hash=? AND revoked_at IS NULL AND expires_at>? LIMIT 1""",
                    (hash_auth_token(session_token), int(time.time())),
                ).fetchone()
                if not row:
                    return jsonify({
                        "status": "error",
                        "code": "UNAUTHORIZED",
                        "message": "Сессия истекла. Войди через Telegram ещё раз.",
                    }), 401

                try:
                    session_user = json.loads(row["user_data"] or "{}")
                except (TypeError, ValueError, json.JSONDecodeError):
                    session_user = {}
                if not isinstance(session_user, dict):
                    session_user = {}
                telegram_user_id = str(row["telegram_user_id"] or "").strip()
                if not telegram_user_id.isdigit():
                    return jsonify({"status": "error", "code": "UNAUTHORIZED", "message": "Некорректная сессия."}), 401

                g.telegram_user = session_user
                g.telegram_user_id = telegram_user_id
                g.fx_user_id = str(row["user_id"])
                ensure_user_identity(conn, telegram_user_id)
                if int(row["last_used_at"] or 0) <= int(time.time()) - 600:
                    conn.execute(
                        "UPDATE auth_sessions SET last_used_at=? WHERE token_hash=? AND revoked_at IS NULL",
                        (int(time.time()), hash_auth_token(session_token)),
                    )
        except sqlite3.Error:
            logger.exception("Could not validate FX browser session")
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

app.register_blueprint(create_account_social_blueprint(
    require_telegram_user=require_telegram_user,
    db_session=db_session,
    ensure_user_identity=ensure_user_identity,
    utc_now=utc_now,
    is_admin_provider=lambda telegram_id: str(telegram_id) in parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", "")),
))

app.register_blueprint(create_telegram_oidc_blueprint(
    db_session=db_session,
    ensure_user_identity=ensure_user_identity,
    client_id=TELEGRAM_OIDC_CLIENT_ID,
    client_secret=TELEGRAM_OIDC_CLIENT_SECRET,
    redirect_uri=TELEGRAM_OIDC_REDIRECT_URI,
    frontend_url=TELEGRAM_OIDC_FRONTEND_URL,
    utc_now=utc_now,
))


# Public Telegram bot metadata is safe to expose; the bot token never leaves the server.
_telegram_bot_username_cache = {"value": "", "checked": False}
_telegram_avatar_cache = {}


@app.get("/api/telegram/app-info")
def telegram_app_info():
    if _telegram_bot_username_cache["checked"] and _telegram_bot_username_cache["value"]:
        return jsonify({"status": "ok", "bot_username": _telegram_bot_username_cache["value"]})
    if not BOT_TOKEN:
        return jsonify({"status": "error", "message": "Telegram bot is not configured"}), 503
    try:
        response = requests.get(
            "https://api.telegram.org/bot" + BOT_TOKEN + "/getMe",
            timeout=8,
        )
        payload = response.json()
        username = str((payload.get("result") or {}).get("username") or "").strip().lstrip("@")
        if not response.ok or not payload.get("ok") or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
            return jsonify({"status": "error", "message": "Telegram bot information is unavailable"}), 502
        _telegram_bot_username_cache["value"] = username
        _telegram_bot_username_cache["checked"] = True
        return jsonify({"status": "ok", "bot_username": username})
    except (requests.RequestException, ValueError, TypeError):
        return jsonify({"status": "error", "message": "Telegram bot information is temporarily unavailable"}), 502


def _load_telegram_avatar(telegram_id: str):
    now = time.time()
    cached = _telegram_avatar_cache.get(telegram_id)
    if cached and cached[0] > now:
        return cached[1], cached[2]
    if not BOT_TOKEN:
        return None, None

    api_base = "https://api.telegram.org/bot" + BOT_TOKEN
    try:
        photos_response = requests.get(
            api_base + "/getUserProfilePhotos",
            params={"user_id": telegram_id, "limit": 1},
            timeout=8,
        )
        photos_payload = photos_response.json()
        if not photos_response.ok or not photos_payload.get("ok"):
            return None, None
        photo_sets = (photos_payload.get("result") or {}).get("photos") or []
        if not photo_sets:
            return None, None
        sizes = photo_sets[-1]
        if not isinstance(sizes, list) or not sizes:
            return None, None
        photo = max(
            (item for item in sizes if isinstance(item, dict) and item.get("file_id")),
            key=lambda item: int(item.get("file_size") or 0),
            default=None,
        )
        if not photo:
            return None, None

        file_response = requests.get(
            api_base + "/getFile",
            params={"file_id": str(photo["file_id"])},
            timeout=8,
        )
        file_payload = file_response.json()
        file_path = str((file_payload.get("result") or {}).get("file_path") or "")
        if not file_response.ok or not file_payload.get("ok") or not file_path:
            return None, None

        image_response = requests.get(
            "https://api.telegram.org/file/bot" + BOT_TOKEN + "/" + quote(file_path, safe="/"),
            timeout=12,
        )
        content_type = str(image_response.headers.get("Content-Type") or "").split(";", 1)[0].lower()
        image_data = image_response.content
        if not image_response.ok or content_type not in {"image/jpeg", "image/png", "image/webp"}:
            return None, None
        if not image_data or len(image_data) > 5 * 1024 * 1024:
            return None, None
        _telegram_avatar_cache[telegram_id] = (now + 3600, image_data, content_type)
        return image_data, content_type
    except (requests.RequestException, ValueError, TypeError, KeyError):
        return None, None


@app.get("/api/profiles/<fx_id>/avatar")
def telegram_profile_avatar(fx_id: str):
    public_id = str(fx_id or "").upper()
    if not re.fullmatch(r"FX-[A-F0-9]{10}", public_id):
        return Response(status=404)
    try:
        with db_session() as conn:
            row = conn.execute(
                """SELECT i.provider_user_id
                   FROM users u JOIN user_identities i ON i.user_id=u.user_id
                   WHERE u.public_id=? AND i.provider='telegram'
                   LIMIT 1""",
                (public_id,),
            ).fetchone()
        if not row:
            return Response(status=404)
        image_data, content_type = _load_telegram_avatar(str(row["provider_user_id"]))
        if not image_data or not content_type:
            return Response(status=404)
        response = Response(image_data, mimetype=content_type)
        response.headers["Cache-Control"] = "public, max-age=3600"
        return response
    except sqlite3.Error:
        return Response(status=404)


def _catalog_admin_is_allowed(telegram_id: str) -> bool:
    return str(telegram_id) in parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", ""))


@app.get("/api/catalog/search")
def search_public_catalog():
    """Search only explicitly public, verified catalog cards. No media sources are exposed."""
    query = (request.args.get("q") or "").strip()[:120]
    if len(query) < 2:
        response = jsonify({"status": "ok", "total": 0, "items": []})
        response.headers["Cache-Control"] = "public, max-age=30"
        return response

    try:
        limit = max(1, min(int(request.args.get("limit", 40)), 60))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Некорректный лимит"}), 400

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            items = search_public_tracks(catalog_conn, query, limit=limit)
        response = jsonify({
            "status": "ok",
            "query": query,
            "total": len(items),
            "items": items,
        })
        response.headers["Cache-Control"] = "public, max-age=30"
        return response
    except Exception:
        logger.exception("Public catalog search failed")
        return jsonify({"status": "error", "message": "Не удалось выполнить поиск каталога"}), 500


@app.get("/api/catalog/artists/<public_id>")
def get_public_catalog_artist(public_id: str):
    """Return a published artist card and its published catalog relations."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            item = get_public_artist(catalog_conn, public_id)
        if item is None:
            return jsonify({"status": "error", "message": "Карточка исполнителя не найдена"}), 404
        response = jsonify({"status": "ok", "item": item})
        response.headers["Cache-Control"] = "public, max-age=60"
        return response
    except Exception:
        logger.exception("Public artist card request failed")
        return jsonify({"status": "error", "message": "Не удалось открыть карточку исполнителя"}), 500


@app.post("/api/catalog/collection-artists")
@require_telegram_user
def lookup_collection_public_artists():
    """Resolve the current user's Collection artists to public FX cards."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "Некорректный запрос"}), 400

    names = payload.get("names") if isinstance(payload.get("names"), list) else []
    public_ids = payload.get("public_ids") if isinstance(payload.get("public_ids"), list) else []
    if len(names) > 240 or len(public_ids) > 240:
        return jsonify({"status": "error", "message": "Слишком много исполнителей"}), 400

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            items = lookup_public_collection_artists(
                catalog_conn, names=names, public_ids=public_ids, releases_per_artist=3
            )
        response = jsonify({"status": "ok", "items": items})
        response.headers["Cache-Control"] = "no-store"
        return response
    except Exception:
        logger.exception("Collection artist lookup failed")
        return jsonify({"status": "error", "message": "Не удалось найти исполнителей в каталоге"}), 500


# Public YouTube metadata is cached in a shared SQLite file plus a small
# process-local L1 cache. Collection membership stays in the user's cloud backup.
_YOUTUBE_API_CACHE: Dict[str, Tuple[float, Any]] = {}
_YOUTUBE_API_CACHE_TTL_SECONDS = 900
_YOUTUBE_API_DAILY_BUDGET = 4000
_YOUTUBE_USER_RATE_LIMITS = {
    "resolve": (20, 3600),
    "videos": (1, 60),
    "featured_channels": (20, 3600),
    "featured_detail": (30, 3600),
    # These scopes are used by the FX recommendations endpoints and channel
    # pagination. Keeping them explicit prevents valid requests from being
    # rejected before the YouTube API is called.
    "fx_recommendations": (30, 3600),
    "fx_recommendations_admin": (20, 3600),
    "featured_video_page": (30, 3600),
}


class YouTubeApiError(RuntimeError):
    def __init__(self, code: str, status_code: int = 502):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _youtube_api_error_message(code: str) -> str:
    messages = {
        "YOUTUBE_API_NOT_CONFIGURED": "На сервере не настроен ключ YouTube API.",
        "YOUTUBE_API_KEY_INVALID": "Ключ YouTube API недействителен или ограничен неправильным способом.",
        "YOUTUBE_QUOTA_EXCEEDED": "Google исчерпал дневную квоту YouTube Data API. Попробуй после её сброса.",
        "YOUTUBE_DAILY_BUDGET_REACHED": "Достигнут дневной лимит запросов YouTube в FX. Он обновится после полуночи по тихоокеанскому времени.",
        "YOUTUBE_QUOTA_GUARD_UNAVAILABLE": "Не удалось проверить лимит YouTube API. Попробуй позже.",
        "YOUTUBE_USER_RATE_LIMIT": "Слишком много запросов YouTube за короткое время. Попробуй позже.",
        "YOUTUBE_API_UNAVAILABLE": "YouTube API временно недоступен.",
    }
    return messages.get(
        str(code or ""),
        "Не удалось получить данные YouTube. Попробуй позже.",
    )


def _youtube_quota_date() -> str:
    """YouTube quota resets at midnight Pacific; fall back conservatively if tzdata is absent."""
    try:
        return datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    except Exception:
        return (datetime.now(timezone.utc) - timedelta(hours=8)).date().isoformat()


def _reserve_youtube_api_unit() -> None:
    """Atomically reserve one API unit, keeping a buffer below Google's default daily quota."""
    quota_day = _youtube_quota_date()
    try:
        conn = _youtube_cache_connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT units FROM youtube_quota_usage WHERE quota_date=?",
                (quota_day,),
            ).fetchone()
            used = int(row["units"] or 0) if row else 0
            if used >= _YOUTUBE_API_DAILY_BUDGET:
                conn.rollback()
                raise YouTubeApiError("YOUTUBE_DAILY_BUDGET_REACHED", 503)
            conn.execute(
                """INSERT INTO youtube_quota_usage(quota_date, units, updated_at)
                   VALUES (?, 1, ?)
                   ON CONFLICT(quota_date) DO UPDATE SET
                       units=units+1,
                       updated_at=excluded.updated_at""",
                (quota_day, utc_now()),
            )
            conn.execute(
                "DELETE FROM youtube_quota_usage WHERE quota_date<?",
                (quota_day,),
            )
            conn.commit()
        finally:
            conn.close()
    except YouTubeApiError:
        raise
    except sqlite3.Error:
        logger.warning("YouTube quota guard unavailable; refusing an uncached API request")
        raise YouTubeApiError("YOUTUBE_QUOTA_GUARD_UNAVAILABLE", 503) from None


def _consume_youtube_user_rate_limit(scope: str) -> bool:
    """Apply a per-Telegram-user endpoint limit without storing raw Telegram IDs."""
    policy = _YOUTUBE_USER_RATE_LIMITS.get(scope)
    telegram_id = str(getattr(g, "telegram_user_id", "") or "")
    if not policy or not telegram_id:
        return False
    limit, window_seconds = policy
    principal_hash = hmac.new(
        APP_SECRET_KEY.encode("utf-8"),
        ("youtube-user:" + telegram_id).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    now = int(time.time())
    window_start = (now // window_seconds) * window_seconds
    try:
        conn = _youtube_cache_connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """SELECT request_count FROM youtube_user_rate_limits
                     WHERE principal_hash=? AND scope=? AND window_start=?""",
                (principal_hash, scope, window_start),
            ).fetchone()
            count = int(row["request_count"] or 0) if row else 0
            if count >= limit:
                conn.rollback()
                return False
            conn.execute(
                """INSERT INTO youtube_user_rate_limits
                       (principal_hash, scope, window_start, request_count, updated_at)
                   VALUES (?, ?, ?, 1, ?)
                   ON CONFLICT(principal_hash, scope, window_start) DO UPDATE SET
                       request_count=request_count+1,
                       updated_at=excluded.updated_at""",
                (principal_hash, scope, window_start, utc_now()),
            )
            conn.execute(
                "DELETE FROM youtube_user_rate_limits WHERE window_start<?",
                (now - 86400,),
            )
            conn.commit()
            return True
        finally:
            conn.close()
    except sqlite3.Error:
        logger.warning("YouTube per-user rate limit unavailable; refusing the request")
        return False


def _youtube_api_get(resource: str, params: Dict[str, Any]) -> Dict[str, Any]:
    if not YOUTUBE_API_KEY:
        raise YouTubeApiError("YOUTUBE_API_NOT_CONFIGURED", 503)

    _reserve_youtube_api_unit()
    query = dict(params)
    query["key"] = YOUTUBE_API_KEY
    url = "https://www.googleapis.com/youtube/v3/{}".format(resource)
    try:
        response = requests.get(
            url,
            params=query,
            proxies=HTTP_PROXIES,
            timeout=(5, 15),
        )
    except requests.RequestException:
        raise YouTubeApiError("YOUTUBE_API_UNAVAILABLE", 502) from None

    try:
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if response.status_code != 200:
            reason = ""
            error = payload.get("error") if isinstance(payload, dict) else None
            if isinstance(error, dict):
                errors = error.get("errors") or []
                if errors and isinstance(errors[0], dict):
                    reason = str(errors[0].get("reason") or "")
            if reason in {"keyInvalid", "ipRefererBlocked", "accessNotConfigured"}:
                raise YouTubeApiError("YOUTUBE_API_KEY_INVALID", 503)
            if reason in {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"}:
                raise YouTubeApiError("YOUTUBE_QUOTA_EXCEEDED", 503)
            if response.status_code == 403:
                raise YouTubeApiError("YOUTUBE_API_FORBIDDEN", 503)
            raise YouTubeApiError("YOUTUBE_API_HTTP_{}".format(response.status_code), 502)
        if not isinstance(payload, dict):
            raise YouTubeApiError("YOUTUBE_API_BAD_RESPONSE", 502)
        return payload
    finally:
        response.close()


def _youtube_cache_connect():
    YOUTUBE_CACHE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(YOUTUBE_CACHE_DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS youtube_public_cache (
               cache_key TEXT PRIMARY KEY,
               payload_json TEXT NOT NULL,
               expires_at REAL NOT NULL,
               updated_at TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS youtube_quota_usage (
               quota_date TEXT PRIMARY KEY,
               units INTEGER NOT NULL,
               updated_at TEXT NOT NULL
           )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS youtube_user_rate_limits (
               principal_hash TEXT NOT NULL,
               scope TEXT NOT NULL,
               window_start INTEGER NOT NULL,
               request_count INTEGER NOT NULL,
               updated_at TEXT NOT NULL,
               PRIMARY KEY(principal_hash, scope, window_start)
           )"""
    )
    return conn


def _youtube_cache_get(key: str):
    cached = _YOUTUBE_API_CACHE.get(key)
    if cached:
        expires_at, value = cached
        if expires_at > time.monotonic():
            return value
        _YOUTUBE_API_CACHE.pop(key, None)

    try:
        conn = _youtube_cache_connect()
        try:
            row = conn.execute(
                "SELECT payload_json, expires_at FROM youtube_public_cache WHERE cache_key=?",
                (str(key)[:500],),
            ).fetchone()
            if not row:
                return None
            if float(row["expires_at"] or 0) <= time.time():
                conn.execute(
                    "DELETE FROM youtube_public_cache WHERE cache_key=?",
                    (str(key)[:500],),
                )
                conn.commit()
                return None
            value = json.loads(row["payload_json"])
            _YOUTUBE_API_CACHE[key] = (
                time.monotonic() + max(0, float(row["expires_at"]) - time.time()),
                value,
            )
            return value
        finally:
            conn.close()
    except (sqlite3.Error, ValueError, TypeError):
        logger.warning("YouTube public cache read failed")
        return None


def _youtube_cache_set(key: str, value):
    expires_at = time.time() + _YOUTUBE_API_CACHE_TTL_SECONDS
    _YOUTUBE_API_CACHE[key] = (
        time.monotonic() + _YOUTUBE_API_CACHE_TTL_SECONDS,
        value,
    )
    # Bound process memory if many different public channels are queried.
    if len(_YOUTUBE_API_CACHE) > 500:
        now = time.monotonic()
        expired = [item_key for item_key, item in _YOUTUBE_API_CACHE.items() if item[0] <= now]
        for item_key in expired:
            _YOUTUBE_API_CACHE.pop(item_key, None)
        while len(_YOUTUBE_API_CACHE) > 400:
            _YOUTUBE_API_CACHE.pop(next(iter(_YOUTUBE_API_CACHE)), None)

    try:
        payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        conn = _youtube_cache_connect()
        try:
            conn.execute(
                """INSERT INTO youtube_public_cache(cache_key, payload_json, expires_at, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(cache_key) DO UPDATE SET
                       payload_json=excluded.payload_json,
                       expires_at=excluded.expires_at,
                       updated_at=excluded.updated_at""",
                (str(key)[:500], payload, expires_at, utc_now()),
            )
            # Remove expired entries and keep cache disk usage bounded.
            conn.execute(
                "DELETE FROM youtube_public_cache WHERE expires_at<=?",
                (time.time(),),
            )
            conn.commit()
        finally:
            conn.close()
    except (sqlite3.Error, TypeError, ValueError):
        logger.warning("YouTube public cache write failed")


@app.post("/api/youtube/channel/resolve")
@require_telegram_user
def resolve_youtube_collection_channel():
    """Resolve a public YouTube channel URL/handle to a safe Collection card."""
    payload = request.get_json(silent=True) or {}
    reference = parse_youtube_channel_reference(payload.get("url") if isinstance(payload, dict) else "")
    if not reference:
        return jsonify({
            "status": "error",
            "code": "YOUTUBE_CHANNEL_URL_INVALID",
            "message": "Укажи ссылку на YouTube-канал, @handle или ID канала.",
        }), 400

    cache_key = "channel:{}:{}".format(reference["filter"], reference["value"].casefold())
    cached = _youtube_cache_get(cache_key)
    if cached:
        return jsonify({"status": "ok", "item": cached})
    if not _consume_youtube_user_rate_limit("resolve"):
        return jsonify({
            "status": "error",
            "code": "YOUTUBE_USER_RATE_LIMIT",
            "message": "Слишком много новых каналов за короткое время. Попробуй позже.",
        }), 429

    try:
        result = _youtube_api_get(
            "channels",
            {
                "part": "snippet,contentDetails",
                reference["filter"]: reference["value"],
                "maxResults": 1,
            },
        )
        raw_items = result.get("items") if isinstance(result, dict) else None
        channel = channel_resource_to_collection_item(raw_items[0]) if raw_items else None
        if not channel:
            return jsonify({
                "status": "error",
                "code": "YOUTUBE_CHANNEL_NOT_FOUND",
                "message": "Не удалось найти публичный YouTube-канал.",
            }), 404
        _youtube_cache_set(cache_key, channel)
        _youtube_cache_set("youtube_channel:" + channel["channel_id"], channel)
        response = jsonify({"status": "ok", "item": channel})
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except YouTubeApiError as exc:
        logger.warning("YouTube channel resolve failed (%s)", exc.code)
        return jsonify({
            "status": "error",
            "code": exc.code,
            "message": _youtube_api_error_message(exc.code),
        }), exc.status_code
    except Exception:
        logger.exception("YouTube channel resolve failed unexpectedly")
        return jsonify({
            "status": "error",
            "code": "YOUTUBE_CHANNEL_RESOLVE_FAILED",
            "message": "Не удалось определить YouTube-канал.",
        }), 502



def _youtube_featured_channel_payload(record: Dict[str, Any], channel: Optional[Dict[str, Any]]):
    """Combine curator-written fields with currently cached YouTube channel metadata."""
    source = channel or {}
    channel_id = str(record.get("channel_id") or "")
    custom_title = str(record.get("custom_title") or "").strip()
    return {
        "channel_id": channel_id,
        "title": custom_title or str(source.get("title") or channel_id),
        "custom_title": custom_title,
        "description": str(record.get("editorial_description") or ""),
        "youtube_description": str(source.get("description") or ""),
        "handle": str(source.get("handle") or ""),
        "image_url": str(source.get("image_url") or ""),
        "channel_url": str(source.get("channel_url") or ("https://www.youtube.com/channel/" + channel_id)),
        "display_order": int(record.get("display_order") or 0),
        "visibility_status": str(record.get("visibility_status") or "public"),
    }


@app.get("/api/youtube/featured-channels")
@require_telegram_user
def list_featured_youtube_channels():
    """List the public, curator-selected channels for long-form music mixes."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            records = list_featured_channels(catalog_conn)

        channels_by_id = {}
        missing_ids = []
        for record in records:
            channel_id = str(record.get("channel_id") or "")
            cached = _youtube_cache_get("youtube_channel:" + channel_id)
            if cached:
                channels_by_id[channel_id] = cached
            else:
                missing_ids.append(channel_id)

        # One channels.list request can refresh up to 50 channel records. The API
        # response is placed only in the existing short-lived (15-minute) cache.
        if missing_ids and _consume_youtube_user_rate_limit("featured_channels"):
            for offset in range(0, len(missing_ids), 50):
                batch = missing_ids[offset:offset + 50]
                result = _youtube_api_get(
                    "channels",
                    {
                        "part": "snippet,contentDetails",
                        "id": ",".join(batch),
                        "maxResults": len(batch),
                    },
                )
                raw_items = result.get("items") if isinstance(result, dict) else []
                for raw_channel in raw_items or []:
                    channel = channel_resource_to_collection_item(raw_channel)
                    if channel:
                        channels_by_id[channel["channel_id"]] = channel
                        _youtube_cache_set("youtube_channel:" + channel["channel_id"], channel)

        items = [
            _youtube_featured_channel_payload(
                record, channels_by_id.get(str(record.get("channel_id") or ""))
            )
            for record in records
        ]
        response = jsonify({"status": "ok", "total": len(items), "items": items})
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except YouTubeApiError as exc:
        logger.warning("Featured YouTube channel list failed (%s)", exc.code)
        # Keep the curated directory usable even when YouTube metadata is temporarily
        # unavailable; curator-written names/descriptions remain available.
        try:
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                records = list_featured_channels(catalog_conn)
            items = [_youtube_featured_channel_payload(record, None) for record in records]
            response = jsonify({
                "status": "ok", "total": len(items), "items": items,
                "metadata_error": exc.code,
            })
            response.headers["Cache-Control"] = "private, no-store"
            return response
        except Exception:
            logger.exception("Featured YouTube channel fallback failed")
            return jsonify({
                "status": "error", "code": exc.code,
                "message": _youtube_api_error_message(exc.code),
            }), exc.status_code
    except Exception:
        logger.exception("Featured YouTube channel directory failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_FEATURED_CHANNELS_FAILED",
            "message": "Не удалось загрузить список музыкальных миксеров.",
        }), 500


def _youtube_load_channel_metadata(channel_id: str) -> Optional[Dict[str, Any]]:
    """Load channel metadata from the short-lived cache or YouTube Data API."""
    channel = _youtube_cache_get("youtube_channel:" + channel_id)
    if channel:
        return channel
    channel_result = _youtube_api_get(
        "channels",
        {"part": "snippet,contentDetails", "id": channel_id, "maxResults": 1},
    )
    raw_channels = channel_result.get("items") if isinstance(channel_result, dict) else []
    channel = channel_resource_to_collection_item(raw_channels[0]) if raw_channels else None
    if channel:
        _youtube_cache_set("youtube_channel:" + channel_id, channel)
    return channel


def _youtube_channel_upload_page(
    channel: Dict[str, Any], page_token: str = "", *, rate_limit_scope: str = "featured_video_page"
) -> Dict[str, Any]:
    """Get one cached page of public uploads, with YouTube's 50-item page size."""
    channel_id = str(channel.get("channel_id") or "")
    token_digest = hashlib.sha256(page_token.encode("utf-8")).hexdigest()[:20]
    cache_key = "youtube_uploads_page:{}:{}".format(channel_id, token_digest)
    cached = _youtube_cache_get(cache_key)
    if cached is not None:
        return cached
    if rate_limit_scope and not _consume_youtube_user_rate_limit(rate_limit_scope):
        raise YouTubeApiError("YOUTUBE_USER_RATE_LIMIT", 429)
    uploads_id = str(channel.get("uploads_playlist_id") or "")
    if not uploads_id:
        result = {"videos": [], "next_page_token": ""}
        _youtube_cache_set(cache_key, result)
        return result
    params = {
        "part": "snippet,contentDetails",
        "playlistId": uploads_id,
        "maxResults": 50,
    }
    if page_token:
        params["pageToken"] = page_token
    payload = _youtube_api_get("playlistItems", params)
    result = {
        "videos": playlist_items_to_videos(payload, fallback_channel=channel),
        "next_page_token": str(payload.get("nextPageToken") or "")[:500],
    }
    _youtube_cache_set(cache_key, result)
    return result


@app.get("/api/youtube/featured-channels/<channel_id>")
@app.get("/api/youtube/channels/<channel_id>")
@require_telegram_user
def get_featured_youtube_channel(channel_id: str):
    """Return a channel card and the first page of public uploads.

    Curated channels include the FX-written description. A saved channel that
    is not in the public directory still opens a normal YouTube channel card.
    """
    normalized = normalize_channel_id(channel_id)
    if not normalized:
        return jsonify({"status": "error", "message": "Некорректный ID YouTube-канала"}), 400
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            record = get_featured_channel(catalog_conn, normalized)
        is_featured = bool(record)
        if not record:
            record = {
                "channel_id": normalized,
                "custom_title": "",
                "editorial_description": "",
                "display_order": 0,
                "visibility_status": "public",
            }

        channel = _youtube_cache_get("youtube_channel:" + normalized)
        channel_was_cached = bool(channel)
        if not channel:
            if not _consume_youtube_user_rate_limit("featured_detail"):
                raise YouTubeApiError("YOUTUBE_USER_RATE_LIMIT", 429)
            channel = _youtube_load_channel_metadata(normalized)
        if not channel:
            return jsonify({
                "status": "error", "code": "YOUTUBE_CHANNEL_NOT_FOUND",
                "message": "Публичный YouTube-канал не найден.",
            }), 404

        page = _youtube_channel_upload_page(
            channel, "", rate_limit_scope=("featured_detail" if channel_was_cached else "")
        )
        payload = _youtube_featured_channel_payload(record, channel)
        payload["is_featured"] = is_featured
        response = jsonify({
            "status": "ok",
            "item": payload,
            "videos": page["videos"],
            "next_page_token": page["next_page_token"],
        })
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except YouTubeApiError as exc:
        logger.warning("YouTube channel detail failed (%s)", exc.code)
        return jsonify({
            "status": "error", "code": exc.code,
            "message": _youtube_api_error_message(exc.code),
        }), exc.status_code
    except Exception:
        logger.exception("YouTube channel detail failed unexpectedly")
        return jsonify({
            "status": "error", "code": "YOUTUBE_CHANNEL_FAILED",
            "message": "Не удалось открыть карточку музыкального миксера.",
        }), 502


@app.get("/api/youtube/featured-channels/<channel_id>/videos")
@app.get("/api/youtube/channels/<channel_id>/videos")
@require_telegram_user
def list_youtube_channel_video_page(channel_id: str):
    """Return the next page of a channel's public uploads."""
    normalized = normalize_channel_id(channel_id)
    page_token = str(request.args.get("pageToken") or "").strip()
    if not normalized:
        return jsonify({"status": "error", "message": "Некорректный ID YouTube-канала"}), 400
    if len(page_token) > 500:
        return jsonify({"status": "error", "message": "Некорректный токен страницы"}), 400
    try:
        channel = _youtube_cache_get("youtube_channel:" + normalized)
        if not channel:
            if not _consume_youtube_user_rate_limit("featured_detail"):
                raise YouTubeApiError("YOUTUBE_USER_RATE_LIMIT", 429)
            channel = _youtube_load_channel_metadata(normalized)
        if not channel:
            return jsonify({"status": "error", "message": "YouTube-канал не найден"}), 404
        page = _youtube_channel_upload_page(channel, page_token)
        response = jsonify({
            "status": "ok",
            "videos": page["videos"],
            "next_page_token": page["next_page_token"],
        })
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except YouTubeApiError as exc:
        return jsonify({
            "status": "error", "code": exc.code,
            "message": _youtube_api_error_message(exc.code),
        }), exc.status_code
    except Exception:
        logger.exception("YouTube channel video page failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_CHANNEL_VIDEOS_FAILED",
            "message": "Не удалось загрузить следующую страницу видео.",
        }), 502


@app.post("/api/youtube/admin/featured-channels")
@require_telegram_user
def create_featured_youtube_channel():
    """Add a curator-selected public YouTube channel to the shared directory."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "code": "CATALOG_ADMIN_REQUIRED",
                        "message": "Нет доступа к управлению каталогом"}), 403

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "Некорректный запрос"}), 400
    reference = parse_youtube_channel_reference(payload.get("url"))
    if not reference:
        return jsonify({
            "status": "error", "code": "YOUTUBE_CHANNEL_URL_INVALID",
            "message": "Укажи ссылку на YouTube-канал или @handle.",
        }), 400

    cache_key = "channel:{}:{}".format(reference["filter"], reference["value"].casefold())
    channel = _youtube_cache_get(cache_key)
    try:
        if not channel:
            if not _consume_youtube_user_rate_limit("resolve"):
                return jsonify({
                    "status": "error", "code": "YOUTUBE_USER_RATE_LIMIT",
                    "message": "Слишком много новых каналов. Попробуй немного позже.",
                }), 429
            result = _youtube_api_get(
                "channels",
                {
                    "part": "snippet,contentDetails",
                    reference["filter"]: reference["value"],
                    "maxResults": 1,
                },
            )
            raw_items = result.get("items") if isinstance(result, dict) else []
            channel = channel_resource_to_collection_item(raw_items[0]) if raw_items else None
        if not channel:
            return jsonify({
                "status": "error", "code": "YOUTUBE_CHANNEL_NOT_FOUND",
                "message": "Не удалось найти публичный YouTube-канал.",
            }), 404

        _youtube_cache_set(cache_key, channel)
        _youtube_cache_set("youtube_channel:" + channel["channel_id"], channel)

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            current = get_featured_channel(
                catalog_conn, channel["channel_id"], include_hidden=True
            )
            if current:
                return jsonify({
                    "status": "error", "code": "YOUTUBE_CHANNEL_ALREADY_FEATURED",
                    "message": "Этот канал уже есть в общем списке.",
                }), 409
            next_order = catalog_conn.execute(
                "SELECT COALESCE(MAX(display_order), -1) + 1 FROM youtube_featured_channels"
            ).fetchone()[0]
            item = create_featured_channel(
                catalog_conn,
                channel_id=channel["channel_id"],
                custom_title=payload.get("custom_title", ""),
                editorial_description=payload.get("editorial_description", ""),
                display_order=int(next_order),
                now=utc_now(),
            )
            catalog_conn.commit()

        response = jsonify({
            "status": "ok",
            "item": _youtube_featured_channel_payload(item, channel),
        })
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except YouTubeApiError as exc:
        logger.warning("Curated YouTube channel resolve failed (%s)", exc.code)
        return jsonify({
            "status": "error", "code": exc.code,
            "message": _youtube_api_error_message(exc.code),
        }), exc.status_code
    except Exception:
        logger.exception("Curated YouTube channel create failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_FEATURED_CHANNEL_CREATE_FAILED",
            "message": "Не удалось добавить канал в общий список.",
        }), 500


@app.patch("/api/youtube/admin/featured-channels/<channel_id>")
@require_telegram_user
def update_featured_youtube_channel(channel_id: str):
    """Edit curator-written title/description or hide a curated channel."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "code": "CATALOG_ADMIN_REQUIRED",
                        "message": "Нет доступа к управлению каталогом"}), 403
    normalized = normalize_channel_id(channel_id)
    if not normalized:
        return jsonify({"status": "error", "message": "Некорректный ID YouTube-канала"}), 400
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "Некорректный запрос"}), 400

    allowed = {"custom_title", "editorial_description", "display_order", "visibility_status"}
    if not any(key in payload for key in allowed):
        return jsonify({"status": "error", "message": "Нет полей для обновления"}), 400
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            item = update_featured_channel(
                catalog_conn,
                normalized,
                custom_title=payload.get("custom_title") if "custom_title" in payload else None,
                editorial_description=payload.get("editorial_description") if "editorial_description" in payload else None,
                display_order=payload.get("display_order") if "display_order" in payload else None,
                visibility_status=payload.get("visibility_status") if "visibility_status" in payload else None,
                now=utc_now(),
            )
            catalog_conn.commit()
        if not item:
            return jsonify({"status": "error", "message": "Канал не найден"}), 404
        channel = _youtube_cache_get("youtube_channel:" + normalized)
        response = jsonify({
            "status": "ok",
            "item": _youtube_featured_channel_payload(item, channel),
        })
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except (TypeError, ValueError, OverflowError) as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    except Exception:
        logger.exception("Curated YouTube channel update failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_FEATURED_CHANNEL_UPDATE_FAILED",
            "message": "Не удалось сохранить описание канала.",
        }), 500


@app.get("/api/youtube/recommended-videos")
@require_telegram_user
def list_fx_recommended_youtube_videos():
    """Return curator-selected video IDs with YouTube metadata from the short-lived cache."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            records = list_recommended_videos(catalog_conn, limit=50)

        missing_ids = []
        videos_by_id = {}
        for record in records:
            video_id = str(record.get("video_id") or "")
            cached = _youtube_cache_get("youtube_video:" + video_id)
            if cached:
                videos_by_id[video_id] = cached
            else:
                missing_ids.append(video_id)

        metadata_error = ""
        if missing_ids and _consume_youtube_user_rate_limit("fx_recommendations"):
            try:
                payload = _youtube_api_get(
                    "videos",
                    {"part": "snippet,contentDetails", "id": ",".join(missing_ids[:50])},
                )
                raw_items = payload.get("items") if isinstance(payload, dict) else []
                for raw_item in raw_items or []:
                    video = youtube_video_resource_to_item(raw_item)
                    if video:
                        videos_by_id[video["video_id"]] = video
                        _youtube_cache_set("youtube_video:" + video["video_id"], video)
            except YouTubeApiError as exc:
                metadata_error = exc.code
                logger.warning("FX recommended video metadata refresh failed (%s)", exc.code)
        elif missing_ids:
            metadata_error = "YOUTUBE_USER_RATE_LIMIT"

        items = []
        for record in records:
            video_id = str(record.get("video_id") or "")
            video = dict(videos_by_id.get(video_id) or {})
            video.setdefault("video_id", video_id)
            video.setdefault("channel_id", str(record.get("channel_id") or ""))
            video.setdefault("video_url", "https://www.youtube.com/watch?v=" + video_id)
            video.setdefault("title", "YouTube video")
            video.setdefault("channel_title", "")
            video.setdefault("thumbnail_url", "")
            video["curator_note"] = str(record.get("curator_note") or "")
            video["display_order"] = int(record.get("display_order") or 0)
            items.append(video)

        response = jsonify({
            "status": "ok",
            "total": len(items),
            "items": items,
            "metadata_error": metadata_error,
        })
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except Exception:
        logger.exception("FX recommended videos list failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_RECOMMENDATIONS_FAILED",
            "message": "Не удалось загрузить раздел «FX советует».",
        }), 500


@app.post("/api/youtube/admin/recommended-videos")
@require_telegram_user
def create_fx_recommended_youtube_video():
    """Validate a video URL with YouTube and add only its IDs to the FX catalog."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "code": "CATALOG_ADMIN_REQUIRED",
                        "message": "Нет доступа к управлению каталогом"}), 403
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "Некорректный запрос"}), 400
    video_id = parse_youtube_video_reference(payload.get("url"))
    if not video_id:
        return jsonify({
            "status": "error", "code": "YOUTUBE_VIDEO_URL_INVALID",
            "message": "Укажи ссылку на YouTube-видео.",
        }), 400
    try:
        video = _youtube_cache_get("youtube_video:" + video_id)
        if not video:
            if not _consume_youtube_user_rate_limit("fx_recommendations_admin"):
                raise YouTubeApiError("YOUTUBE_USER_RATE_LIMIT", 429)
            result = _youtube_api_get(
                "videos",
                {"part": "snippet,contentDetails", "id": video_id, "maxResults": 1},
            )
            raw_items = result.get("items") if isinstance(result, dict) else []
            video = youtube_video_resource_to_item(raw_items[0]) if raw_items else None
            if video:
                _youtube_cache_set("youtube_video:" + video_id, video)
        if not video or not normalize_channel_id(video.get("channel_id")):
            return jsonify({
                "status": "error", "code": "YOUTUBE_VIDEO_NOT_FOUND",
                "message": "Не удалось найти доступное публичное видео по этой ссылке.",
            }), 404

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            item = create_recommended_video(
                catalog_conn,
                video_id=video_id,
                channel_id=video["channel_id"],
                curator_note=str(payload.get("curator_note") or ""),
                now=utc_now(),
            )
            catalog_conn.commit()
        result_item = dict(video)
        result_item["curator_note"] = item["curator_note"]
        result_item["display_order"] = item["display_order"]
        response = jsonify({"status": "ok", "item": result_item})
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except sqlite3.IntegrityError:
        return jsonify({
            "status": "error", "code": "YOUTUBE_VIDEO_ALREADY_RECOMMENDED",
            "message": "Это видео уже добавлено в раздел «FX советует».",
        }), 409
    except YouTubeApiError as exc:
        return jsonify({
            "status": "error", "code": exc.code,
            "message": _youtube_api_error_message(exc.code),
        }), exc.status_code
    except (TypeError, ValueError, OverflowError) as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    except Exception:
        logger.exception("FX recommended video create failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_RECOMMENDATION_CREATE_FAILED",
            "message": "Не удалось добавить видео в «FX советует».",
        }), 500


@app.delete("/api/youtube/admin/recommended-videos/<video_id>")
@require_telegram_user
def delete_fx_recommended_youtube_video(video_id: str):
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "code": "CATALOG_ADMIN_REQUIRED",
                        "message": "Нет доступа к управлению каталогом"}), 403
    normalized = normalize_video_id(video_id)
    if not normalized:
        return jsonify({"status": "error", "message": "Некорректный ID YouTube-видео"}), 400
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            deleted = delete_recommended_video(catalog_conn, normalized)
            catalog_conn.commit()
        if not deleted:
            return jsonify({"status": "error", "message": "Рекомендация не найдена"}), 404
        return jsonify({"status": "ok", "deleted": True})
    except Exception:
        logger.exception("FX recommended video delete failed")
        return jsonify({
            "status": "error", "code": "YOUTUBE_RECOMMENDATION_DELETE_FAILED",
            "message": "Не удалось удалить рекомендацию.",
        }), 500


@app.post("/api/youtube/collection-videos")
@require_telegram_user
def list_youtube_collection_videos():
    """Return recent public uploads for channel IDs from the current user's Collection."""
    payload = request.get_json(silent=True) or {}
    raw_ids = payload.get("channel_ids") if isinstance(payload, dict) else []
    if not isinstance(raw_ids, list) or len(raw_ids) > 20:
        return jsonify({
            "status": "error",
            "code": "YOUTUBE_CHANNEL_LIMIT",
            "message": "Можно запросить не более 20 каналов за раз.",
        }), 400

    channel_ids = []
    seen = set()
    for raw_id in raw_ids:
        channel_id = str(raw_id or "").strip()
        if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel_id):
            continue
        if channel_id not in seen:
            seen.add(channel_id)
            channel_ids.append(channel_id)
    if not channel_ids:
        return jsonify({"status": "ok", "items": [], "channels": []})

    try:
        # Cache each public channel/feed independently so users with overlapping
        # channel subscriptions reuse the same public metadata and quota.
        channels_by_id = {}
        feeds_by_id = {}
        uncached_channel_ids = []
        uncached_feed_ids = []

        for channel_id in channel_ids:
            channel = _youtube_cache_get("youtube_channel:" + channel_id)
            feed = _youtube_cache_get("youtube_feed:" + channel_id)
            if channel:
                channels_by_id[channel_id] = channel
            else:
                uncached_channel_ids.append(channel_id)
            if feed is not None:
                feeds_by_id[channel_id] = feed
            else:
                uncached_feed_ids.append(channel_id)

        if (uncached_channel_ids or uncached_feed_ids) and not _consume_youtube_user_rate_limit("videos"):
            return jsonify({
                "status": "error",
                "code": "YOUTUBE_USER_RATE_LIMIT",
                "message": "Обновления YouTube уже недавно проверялись. Попробуй через минуту.",
            }), 429

        if uncached_channel_ids:
            channel_result = _youtube_api_get(
                "channels",
                {
                    "part": "snippet,contentDetails",
                    "id": ",".join(uncached_channel_ids),
                    "maxResults": min(50, len(uncached_channel_ids)),
                },
            )
            raw_channels = channel_result.get("items") if isinstance(channel_result, dict) else []
            for raw_channel in raw_channels or []:
                channel = channel_resource_to_collection_item(raw_channel)
                if channel:
                    channels_by_id[channel["channel_id"]] = channel
                    _youtube_cache_set("youtube_channel:" + channel["channel_id"], channel)

        for channel_id in uncached_feed_ids:
            channel = channels_by_id.get(channel_id)
            if not channel:
                continue
            uploads_id = str(channel.get("uploads_playlist_id") or "")
            if not uploads_id:
                feeds_by_id[channel_id] = []
                _youtube_cache_set("youtube_feed:" + channel_id, [])
                continue
            try:
                playlist = _youtube_api_get(
                    "playlistItems",
                    {
                        "part": "snippet,contentDetails",
                        "playlistId": uploads_id,
                        "maxResults": 5,
                    },
                )
            except YouTubeApiError as exc:
                # A deleted/disabled uploads playlist should not hide videos
                # from other followed channels. Quota/key/network errors still
                # abort the response so the UI can report them.
                if exc.code in {"YOUTUBE_API_HTTP_404", "YOUTUBE_API_FORBIDDEN"}:
                    feeds_by_id[channel_id] = []
                    _youtube_cache_set("youtube_feed:" + channel_id, [])
                    continue
                raise

            feed = playlist_items_to_videos(playlist, fallback_channel=channel)
            feeds_by_id[channel_id] = feed
            _youtube_cache_set("youtube_feed:" + channel_id, feed)

        channels = [
            channels_by_id[channel_id]
            for channel_id in channel_ids
            if channel_id in channels_by_id
        ]
        videos = []
        for channel_id in channel_ids:
            videos.extend(feeds_by_id.get(channel_id) or [])

        videos.sort(
            key=lambda item: str(item.get("published_at") or ""),
            reverse=True,
        )
        result = {
            "items": videos[:40],
            "channels": [
                {
                    "channel_id": channel["channel_id"],
                    "title": channel["title"],
                    "image_url": channel["image_url"],
                    "channel_url": channel["channel_url"],
                }
                for channel in channels
            ],
        }
        response = jsonify({"status": "ok", **result})
        response.headers["Cache-Control"] = "private, no-store"
        return response
    except YouTubeApiError as exc:
        logger.warning("YouTube Collection videos failed (%s)", exc.code)
        return jsonify({
            "status": "error",
            "code": exc.code,
            "message": _youtube_api_error_message(exc.code),
        }), exc.status_code
    except Exception:
        logger.exception("YouTube Collection video lookup failed unexpectedly")
        return jsonify({
            "status": "error",
            "code": "YOUTUBE_VIDEOS_UNAVAILABLE",
            "message": "Не удалось загрузить новые видео.",
        }), 502


@app.get("/api/catalog/artists")
def list_public_catalog_artists():
    """List recently published artist cards for the public FX catalog."""
    query = (request.args.get("q") or "").strip()[:120]
    try:
        limit = max(1, min(int(request.args.get("limit", 24)), 60))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Некорректный лимит"}), 400

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            items = list_public_artists(catalog_conn, query=query, limit=limit)
        response = jsonify({
            "status": "ok",
            "total": len(items),
            "items": items,
        })
        response.headers["Cache-Control"] = "public, max-age=30"
        return response
    except Exception:
        logger.exception("Public catalog artist directory failed")
        return jsonify({"status": "error", "message": "Не удалось загрузить карточки исполнителей"}), 500


@app.post("/api/catalog/admin/seed-popular-artists")
@require_telegram_user
def seed_popular_artists_catalog():
    """Queue the curated artist seed list; provider lookups run in GitHub Actions."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({
            "status": "error",
            "code": "CATALOG_ADMIN_REQUIRED",
            "message": "Нет доступа к управлению каталогом",
        }), 403

    try:
        from backend.catalog_popular_artists import enqueue_popular_artist_seed_jobs

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            result = enqueue_popular_artist_seed_jobs(catalog_conn)
        return jsonify({"status": "ok", "queued": True, **result}), 202
    except Exception:
        logger.exception("Could not enqueue popular FX artists")
        return jsonify({"status": "error", "message": "Не удалось поставить исполнителей в очередь"}), 500


@app.get("/api/catalog/admin/seed-popular-artists/status")
@require_telegram_user
def popular_artists_seed_status():
    """Read the progress of the durable popular artist import queue."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({
            "status": "error",
            "code": "CATALOG_ADMIN_REQUIRED",
            "message": "Нет доступа к управлению каталогом",
        }), 403
    try:
        from backend.catalog_popular_artists import get_popular_artist_seed_queue_status

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            result = get_popular_artist_seed_queue_status(catalog_conn)
        return jsonify({"status": "ok", **result})
    except Exception:
        logger.exception("Could not read popular FX artist queue status")
        return jsonify({"status": "error", "message": "Не удалось прочитать состояние импорта"}), 500


@app.get("/api/catalog/releases")
def list_public_catalog_releases():
    """List recent published release cards for the Home discovery page."""
    try:
        limit = max(1, min(int(request.args.get("limit", 16)), 60))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Некорректный лимит"}), 400

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            items = list_public_releases(catalog_conn, limit=limit)
        response = jsonify({
            "status": "ok",
            "total": len(items),
            "items": items,
        })
        response.headers["Cache-Control"] = "public, max-age=60"
        return response
    except Exception:
        logger.exception("Public catalog release list failed")
        return jsonify({"status": "error", "message": "Не удалось загрузить релизы"}), 500





@app.get("/api/catalog/releases/<public_id>")
def get_public_catalog_release(public_id: str):
    """Return a published release card and its published tracks."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            item = get_public_release(catalog_conn, public_id)
        if item is None:
            return jsonify({"status": "error", "message": "Карточка релиза не найдена"}), 404
        response = jsonify({"status": "ok", "item": item})
        response.headers["Cache-Control"] = "public, max-age=60"
        return response
    except Exception:
        logger.exception("Public release card request failed")
        return jsonify({"status": "error", "message": "Не удалось открыть карточку релиза"}), 500



@app.get("/api/catalog/discovery/tracks")
def list_public_discovery_tracks():
    """Return a shared feed of playable FX tracks and posts from the configured archive."""
    try:
        limit = max(1, min(int(request.args.get("limit", 24)), 500))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Некорректный лимит"}), 400

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            ensure_discovery_feed_schema(catalog_conn)
            archive_items = list_archive_discovery_tracks(catalog_conn, limit=limit)
            catalog_items = list_public_playable_tracks(catalog_conn, limit=limit)
        # Alternate both sources so a busy Telegram archive does not hide
        # already-published FX Collection tracks from the shared feed.
        items = []
        for index in range(max(len(archive_items), len(catalog_items))):
            if index < len(archive_items):
                items.append(archive_items[index])
            if index < len(catalog_items):
                items.append(catalog_items[index])
        items = items[:limit]
        response = jsonify({"status": "ok", "total": len(items), "items": items})
        response.headers["Cache-Control"] = "public, max-age=30"
        return response
    except Exception:
        logger.exception("Public discovery feed failed")
        return jsonify({"status": "error", "message": "Не удалось загрузить музыкальную ленту"}), 500


@app.get("/api/catalog/discovery/archive/<int:track_id>/stream-url")
def create_archive_discovery_stream_url(track_id: int):
    """Mint a short-lived URL for an audio post intentionally placed in the FX archive."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            source = get_archive_discovery_track(catalog_conn, int(track_id))
        if not source or not source["telegram_file_id"]:
            return jsonify({"status": "error", "message": "Трек не найден в общей ленте"}), 404
        token = catalog_preview_signer.dumps({
            "audience": "public-archive-discovery",
            "archive_id": int(track_id),
        })
        stream_url = (
            request.url_root.rstrip("/")
            + "/api/catalog/public-archive-stream/"
            + str(int(track_id))
            + "?token="
            + quote(token, safe="")
        )
        response = jsonify({"status": "ok", "url": stream_url, "direct": False})
        response.headers["Cache-Control"] = "no-store"
        return response
    except Exception:
        logger.exception("Archive discovery stream URL creation failed for track %s", track_id)
        return jsonify({"status": "error", "message": "Не удалось подготовить воспроизведение"}), 500


@app.route("/api/catalog/public-archive-stream/<int:track_id>", methods=["GET", "HEAD"])
def stream_public_archive_discovery_audio(track_id: int):
    """Stream only audio that has been posted to the configured public FX archive."""
    token = request.args.get("token", "")
    try:
        payload = catalog_preview_signer.loads(
            token, max_age=CATALOG_PREVIEW_TOKEN_MAX_AGE_SECONDS
        )
        token_track_id = int(payload.get("archive_id", -1))
        audience = str(payload.get("audience") or "")
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return jsonify({"status": "error", "message": "Ссылка на аудио недействительна или устарела"}), 403

    if audience != "public-archive-discovery" or token_track_id != int(track_id):
        return jsonify({"status": "error", "message": "Нет доступа к этому аудиоисточнику"}), 403
    if not BOT_TOKEN:
        return jsonify({"status": "error", "message": "На сервере не настроен Telegram Bot API"}), 503

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            source = get_archive_discovery_track(catalog_conn, int(track_id))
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
            logger.warning("Public archive audio returned HTTP %s for track_id=%s", status_code, track_id)
            return jsonify({"status": "error", "message": "Не удалось получить аудио из Telegram"}), 502

        return _forward_file_response(
            upstream,
            str(source["mime_type"] or "audio/mpeg"),
            is_head=request.method == "HEAD",
        )
    except requests.RequestException as exc:
        logger.warning("Public archive audio stream failed (%s)", type(exc).__name__)
        return jsonify({"status": "error", "message": "Ошибка связи с Telegram при загрузке аудио"}), 502
    except Exception:
        logger.exception("Public archive audio stream failed for track %s", track_id)
        return jsonify({"status": "error", "message": "Не удалось воспроизвести трек"}), 500


@app.get("/api/catalog/discovery/tracks/<public_id>/stream-url")
def create_public_discovery_stream_url(public_id: str):
    """Mint a short-lived URL only for an explicitly shareable public catalog source."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            source = get_public_track_audio_source(catalog_conn, public_id)
        if not source:
            return jsonify({
                "status": "error",
                "message": "Для этого трека нет доступного общего аудиоисточника",
            }), 404

        source_url = str(source.get("source_url") or "").strip()
        if source_url:
            parsed = urlparse(source_url)
            if parsed.scheme != "https" or not parsed.netloc:
                return jsonify({"status": "error", "message": "Недопустимый адрес аудиоисточника"}), 409
            response = jsonify({"status": "ok", "url": source_url, "direct": True})
            response.headers["Cache-Control"] = "no-store"
            return response

        if source.get("source_type") != "telegram" or not source.get("telegram_file_id"):
            return jsonify({"status": "error", "message": "Аудиоисточник пока не поддерживается"}), 409

        token = catalog_preview_signer.dumps({
            "audience": "public",
            "source_id": int(source["id"]),
        })
        stream_url = (
            request.url_root.rstrip("/")
            + "/api/catalog/public-stream/"
            + str(int(source["id"]))
            + "?token="
            + quote(token, safe="")
        )
        response = jsonify({"status": "ok", "url": stream_url, "direct": False})
        response.headers["Cache-Control"] = "no-store"
        return response
    except Exception:
        logger.exception("Public discovery stream URL creation failed")
        return jsonify({"status": "error", "message": "Не удалось подготовить воспроизведение"}), 500


@app.route("/api/catalog/public-stream/<int:source_id>", methods=["GET", "HEAD"])
def stream_public_discovery_audio(source_id: int):
    """Stream only public, verified tracks whose audio source is explicitly shareable."""
    token = request.args.get("token", "")
    try:
        payload = catalog_preview_signer.loads(
            token, max_age=CATALOG_PREVIEW_TOKEN_MAX_AGE_SECONDS
        )
        token_source_id = int(payload.get("source_id", -1))
        audience = str(payload.get("audience") or "")
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return jsonify({"status": "error", "message": "Ссылка на аудио недействительна или устарела"}), 403

    if audience != "public" or token_source_id != int(source_id):
        return jsonify({"status": "error", "message": "Нет доступа к этому аудиоисточнику"}), 403
    if not BOT_TOKEN:
        return jsonify({"status": "error", "message": "На сервере не настроен Telegram Bot API"}), 503

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            source = get_public_telegram_audio_source(catalog_conn, int(source_id))
        if not source or not source.get("telegram_file_id"):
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
            logger.warning(
                "Public catalog audio returned HTTP %s for source_id=%s",
                status_code, source_id,
            )
            return jsonify({"status": "error", "message": "Не удалось получить аудио из Telegram"}), 502

        return _forward_file_response(
            upstream,
            str(source.get("mime_type") or "audio/mpeg"),
            is_head=request.method == "HEAD",
        )
    except requests.RequestException as exc:
        logger.warning("Public catalog audio stream failed (%s)", type(exc).__name__)
        return jsonify({"status": "error", "message": "Ошибка связи с Telegram при загрузке аудио"}), 502
    except Exception:
        logger.exception("Public catalog audio stream failed for source_id=%s", source_id)
        return jsonify({"status": "error", "message": "Не удалось воспроизвести трек"}), 500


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


def _enqueue_catalog_audio_index(media_id: int) -> bool:
    """Queue new Telegram audio without downloading it inside the webhook request."""
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            queued = enqueue_catalog_media(catalog_conn, media_id)
            catalog_conn.commit()
            return queued
    except Exception as exc:
        # A catalog indexing issue must never block saving the user's Telegram upload.
        logger.warning(
            "Could not queue catalog metadata scan for media %s (%s)",
            media_id, type(exc).__name__,
        )
        return False


def _catalog_admin_media_matches(title: str, artist: str, catalog_rows=None, catalog_conn=None):
    """Build conservative suggestions without mutating or auto-merging catalog rows."""
    if catalog_rows is None:
        if catalog_conn is None:
            return []
        rows = catalog_conn.execute(
            """SELECT t.public_id, t.title,
                      (SELECT a.name FROM track_artists ta
                         JOIN artists a ON a.id=ta.artist_id
                        WHERE ta.track_id=t.id AND ta.role='primary'
                        ORDER BY ta.position, a.name COLLATE NOCASE LIMIT 1) AS primary_artist,
                      (SELECT group_concat(a.name, ', ')
                         FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                        WHERE ta.track_id=t.id) AS artist_names
               FROM tracks t"""
        ).fetchall()
        catalog_rows = [dict(row) for row in rows]
    return find_catalog_matches(title, artist, catalog_rows)


def _personal_media_cover_url(media_row, telegram_id: str):
    media_id = int(media_row["id"])
    embedded_path = _embedded_media_cover_path(media_id)
    if embedded_path or media_row["thumb_file_id"] or media_row["thumb_file_path"]:
        token = _stream_token("cover", media_id, telegram_id)
        return request.url_root.rstrip("/") + "/api/media-cover/{}?token={}".format(media_id, token)
    return _valid_external_cover(media_row["cover_url"])


def _incoming_media_source_label(row) -> str:
    chat_type = str(row["source_chat_type"] or "").casefold()
    chat_title = str(row["source_chat_title"] or "").strip()
    username = str(row["source_username"] or "").strip()
    display_name = str(row["source_display_name"] or "").strip()
    owner_id = str(row["user_id"] or "").strip()

    sender = ("@" + username) if username else display_name
    if chat_type == "private":
        return "Личное сообщение · {}".format(sender or ("Telegram ID " + owner_id))
    if chat_type in {"group", "supergroup"}:
        group = "Группа «{}»".format(chat_title) if chat_title else "Группа"
        return "{} · отправитель {}".format(group, sender or ("Telegram ID " + owner_id))
    if chat_type == "channel":
        return "Канал «{}»".format(chat_title) if chat_title else "Канал · {}".format(owner_id)
    if chat_type:
        return "{} · Telegram ID {}".format(chat_type, owner_id)
    return "Источник не записан · Telegram ID {}".format(owner_id or "неизвестен")

def _catalog_search_source_label(row) -> str:
    """Describe the Telegram source without returning numeric owner identifiers."""
    chat_type = str(row["source_chat_type"] or "").casefold()
    chat_title = str(row["source_chat_title"] or "").strip()
    username = str(row["source_username"] or "").strip()
    display_name = str(row["source_display_name"] or "").strip()
    sender = ("@" + username) if username else display_name

    if chat_type == "private":
        return "Личное сообщение" + (" · " + sender if sender else "")
    if chat_type in {"group", "supergroup"}:
        group = "Группа «{}»".format(chat_title) if chat_title else "Группа"
        return group + (" · отправитель " + sender if sender else "")
    if chat_type == "channel":
        return "Канал «{}»".format(chat_title) if chat_title else "Telegram канал"
    if chat_type:
        return "Telegram · " + chat_type
    return "Источник Telegram не указан"


@app.get("/api/catalog/admin/indexer/status")
@require_telegram_user
def catalog_indexer_admin_status():
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к индексации"}), 403
    try:
        with db_session() as legacy_conn:
            total_audio_media = int(legacy_conn.execute(
                "SELECT COUNT(*) FROM tg_media WHERE media_type='tg_audio'"
            ).fetchone()[0])
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            counts = catalog_indexer_status(catalog_conn)
            metadata_counts = catalog_metadata_enrichment_status(catalog_conn)
            confirmed_artist_count = int(catalog_conn.execute(
                """SELECT COUNT(*) FROM artists
                    WHERE verification_status='verified'
                      AND visibility_status='public'"""
            ).fetchone()[0])
            backfill_row = catalog_conn.execute(
                """SELECT last_media_id, scanned_count, is_complete
                     FROM catalog_indexer_backfill_state WHERE id=1"""
            ).fetchone()
            sample_rows = catalog_conn.execute(
                """SELECT r.metadata_json
                     FROM catalog_index_results r
                     JOIN catalog_index_jobs j ON j.media_id=r.media_id
                    WHERE j.status='completed'
                    ORDER BY r.updated_at DESC, r.media_id DESC
                    LIMIT 1000"""
            ).fetchall()
        metadata_rows = []
        for row in sample_rows:
            try:
                metadata_rows.append(json.loads(row["metadata_json"]))
            except (TypeError, ValueError):
                continue
        release_groups = group_release_candidates(metadata_rows)
        artist_count = len({
            str(item.get("album_artist") or item.get("artist") or "").casefold()
            for item in metadata_rows
            if str(item.get("album_artist") or item.get("artist") or "").strip()
        })
        return jsonify({
            "status": "ok",
            "counts": counts,
            "metadata_enrichment": {
                "counts": metadata_counts,
                "total_jobs": sum(metadata_counts.values()),
                "confirmed_artists": confirmed_artist_count,
            },
            "backfill": {
                "total_audio": total_audio_media,
                "scanned_audio": int(backfill_row["scanned_count"] or 0) if backfill_row else 0,
                "last_media_id": int(backfill_row["last_media_id"] or 0) if backfill_row else 0,
                "complete": bool(backfill_row and backfill_row["is_complete"]),
            },
            "tagged_rows_sampled": len(metadata_rows),
            "candidate_artists_sampled": artist_count,
            "candidate_releases_sampled": len(release_groups),
            "release_candidates": [
                {
                    "artist": item.get("artist"),
                    "title": item.get("title"),
                    "year": item.get("year"),
                    "track_count": item.get("track_count"),
                    "confidence": item.get("confidence"),
                }
                for item in release_groups[:40]
            ],
        })
    except Exception:
        logger.exception("Catalog indexer status failed")
        return jsonify({"status": "error", "message": "Не удалось получить состояние индексации"}), 500


@app.post("/api/catalog/admin/indexer/backfill")
@require_telegram_user
def catalog_indexer_admin_backfill():
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к индексации"}), 403
    payload = request.get_json(silent=True) or {}
    try:
        cursor = max(0, int(payload.get("cursor") or 0))
        limit = max(1, min(int(payload.get("limit") or 500), 500))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Некорректный диапазон сканирования"}), 400

    try:
        # Read only stable integer IDs from backups.db; no source rows are modified.
        with db_session() as legacy_conn:
            rows = legacy_conn.execute(
                """SELECT id FROM tg_media
                    WHERE media_type='tg_audio' AND id>?
                    ORDER BY id LIMIT ?""",
                (cursor, limit),
            ).fetchall()
        media_ids = [int(row["id"]) for row in rows]
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            result = enqueue_catalog_media_page(catalog_conn, media_ids)
            catalog_conn.commit()
            counts = catalog_indexer_status(catalog_conn)
        next_cursor = media_ids[-1] if media_ids else cursor
        return jsonify({
            "status": "ok",
            **result,
            "next_cursor": next_cursor,
            "has_more": len(media_ids) == limit,
            "counts": counts,
        })
    except Exception:
        logger.exception("Catalog indexer backfill failed")
        return jsonify({"status": "error", "message": "Не удалось подготовить медиатеку к индексации"}), 500


def enqueue_catalog_indexer_backfill_for_worker(
    *, target_pending: int = 20
) -> Dict[str, Any]:
    """Automatically top up the index queue from older Telegram audio rows."""
    target = max(1, min(int(target_pending), 500))
    with db_session() as legacy_conn:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            state = catalog_conn.execute(
                """SELECT last_media_id, scanned_count, is_complete
                     FROM catalog_indexer_backfill_state WHERE id=1"""
            ).fetchone()
            if not state:
                raise RuntimeError("CATALOG_BACKFILL_STATE_MISSING")

            before = catalog_indexer_status(catalog_conn)
            active = int(before.get("pending") or 0) + int(before.get("processing") or 0)
            capacity = max(0, target - active)
            cursor = int(state["last_media_id"] or 0)
            scanned = 0
            queued = 0
            complete = bool(state["is_complete"])

            if not complete and capacity > 0:
                batch = enqueue_catalog_backfill_batch(
                    legacy_conn,
                    catalog_conn,
                    cursor=cursor,
                    queue_capacity=capacity,
                    max_page_size=500,
                )
                cursor = int(batch.get("next_cursor") or cursor)
                scanned = int(batch.get("examined") or 0)
                queued = int(batch.get("queued") or 0)
                complete = bool(batch.get("complete"))
                catalog_conn.execute(
                    """UPDATE catalog_indexer_backfill_state
                          SET last_media_id=?,
                              scanned_count=scanned_count+?,
                              is_complete=?,
                              updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                        WHERE id=1""",
                    (cursor, scanned, 1 if complete else 0),
                )
            catalog_conn.commit()
            after = catalog_indexer_status(catalog_conn)
            queue_depth = int(after.get("pending") or 0) + int(after.get("processing") or 0)

    return {
        "queued": queued,
        "scanned": scanned,
        "last_media_id": cursor,
        "complete": complete,
        "queue_depth": queue_depth,
    }


def process_catalog_index_batch(actor_telegram_id: str, limit: int = 1) -> Dict[str, Any]:
    """Process a small batch using the configured bot and an authorized catalog admin."""
    if not _catalog_admin_is_allowed(str(actor_telegram_id)):
        raise PermissionError("CATALOG_ADMIN_REQUIRED")
    try:
        batch_limit = max(1, min(int(limit), 2))
    except (TypeError, ValueError, OverflowError):
        batch_limit = 1
    limit = batch_limit

    processed = 0
    skipped = 0
    failed = 0
    results = []
    for _ in range(limit):
        try:
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                job = claim_next_catalog_index_job(catalog_conn, lease_seconds=180)
        except Exception:
            logger.exception("Catalog indexer could not claim a job")
            failed += 1
            break
        if not job:
            break

        media_id = int(job["media_id"])
        attempts = int(job["attempts"])
        try:
            with db_session() as legacy_conn:
                media = legacy_conn.execute(
                    """SELECT id, media_type, file_id, file_name, title,
                              file_size_bytes, duration_seconds
                         FROM tg_media WHERE id=? LIMIT 1""",
                    (media_id,),
                ).fetchone()

            if not media or str(media["media_type"] or "") != "tg_audio":
                with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                    skip_catalog_index_job(catalog_conn, media_id, "MEDIA_NOT_FOUND_OR_NOT_AUDIO")
                    catalog_conn.commit()
                skipped += 1
                results.append({"media_id": media_id, "status": "skipped"})
                continue

            file_size = int(media["file_size_bytes"] or 0)
            if file_size > MAX_INDEX_AUDIO_BYTES:
                with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                    skip_catalog_index_job(catalog_conn, media_id, "FILE_EXCEEDS_20_MIB_LIMIT")
                    catalog_conn.commit()
                skipped += 1
                results.append({"media_id": media_id, "status": "skipped", "reason": "FILE_TOO_LARGE"})
                continue

            audio_bytes = _download_personal_audio_for_artwork(media_id, actor_telegram_id)
            if not audio_bytes:
                raise RuntimeError("TELEGRAM_DOWNLOAD_UNAVAILABLE")

            metadata = extract_audio_metadata(
                audio_bytes,
                filename=str(media["file_name"] or media["title"] or ""),
            )
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                complete_catalog_index_job(catalog_conn, media_id, metadata)
                entities = build_catalog_entities_from_metadata(
                    catalog_conn, media_id, metadata
                )
                if (
                    str(metadata.get("title") or "").strip()
                    and str(metadata.get("artist") or metadata.get("album_artist") or "").strip()
                ):
                    enqueue_catalog_metadata_job(catalog_conn, media_id)
            processed += 1
            results.append({
                "media_id": media_id,
                "status": "completed",
                "title": metadata.get("title"),
                "artist": metadata.get("album_artist") or metadata.get("artist"),
                "album": metadata.get("album"),
                "confidence": metadata.get("index_confidence"),
                "entity_build_status": entities.get("status"),
                "artist_public_id": entities.get("artist_public_id"),
                "release_public_id": entities.get("release_public_id"),
                "track_public_id": entities.get("track_public_id"),
            })
        except ValueError as exc:
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                skip_catalog_index_job(catalog_conn, media_id, "UNREADABLE_AUDIO_METADATA")
                catalog_conn.commit()
            skipped += 1
            results.append({"media_id": media_id, "status": "skipped", "reason": "UNREADABLE_AUDIO"})
        except Exception as exc:
            logger.warning(
                "Catalog metadata scan failed for media %s (%s)",
                media_id, type(exc).__name__,
            )
            try:
                with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                    state = fail_catalog_index_job(
                        catalog_conn, media_id, attempts,
                        "DEPENDENCY_UNAVAILABLE" if isinstance(exc, RuntimeError) else "SOURCE_UNAVAILABLE",
                    )
                    catalog_conn.commit()
                results.append({"media_id": media_id, "status": state})
            except Exception:
                logger.exception("Could not save catalog indexer failure state")
            failed += 1

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            counts = catalog_indexer_status(catalog_conn)
    except Exception:
        counts = {}
    return {
        "status": "ok",
        "processed": processed,
        "skipped": skipped,
        "failed": failed,
        "results": results,
        "counts": counts,
    }


@app.post("/api/catalog/admin/indexer/process")
@require_telegram_user
def catalog_indexer_admin_process():
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к индексации"}), 403
    payload = request.get_json(silent=True) or {}
    try:
        limit = max(1, min(int(payload.get("limit") or 1), 2))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Некорректный размер порции"}), 400
    try:
        result = process_catalog_index_batch(g.telegram_user_id, limit)
        return jsonify({"status": "ok", **result})
    except Exception:
        logger.exception("Catalog indexer batch failed")
        return jsonify({"status": "error", "message": "Не удалось выполнить пакет индексации"}), 500


@app.post("/api/internal/catalog/indexer/process")
def catalog_indexer_worker_process():
    """Run a bounded indexer batch from an external scheduler using a dedicated bearer token.

    This endpoint never returns media IDs, user identifiers, file IDs, or tag payloads.
    Configure the same FX_INDEXER_WORKER_TOKEN in private_config.py and GitHub Actions.
    """
    expected_token = _setting("FX_INDEXER_WORKER_TOKEN", "")
    if not worker_token_is_valid(request.headers.get("Authorization", ""), expected_token):
        # Do not advertise this endpoint to unauthenticated callers.
        return jsonify({"status": "error", "message": "Not found"}), 404

    admin_ids = sorted(parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", "")))
    if not admin_ids:
        logger.error("Catalog indexer worker has no configured catalog admin")
        return jsonify({"status": "error", "message": "Indexer admin is not configured"}), 503

    payload = request.get_json(silent=True) or {}
    try:
        limit = max(1, min(int(payload.get("limit") or 2), 2))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Invalid batch limit"}), 400

    try:
        backfill = enqueue_catalog_indexer_backfill_for_worker(target_pending=20)
        result = process_catalog_index_batch(admin_ids[0], limit)
        # Aggregate-only response: personal file metadata stays server-side.
        return jsonify({
            "status": "ok",
            "processed": int(result.get("processed") or 0),
            "skipped": int(result.get("skipped") or 0),
            "failed": int(result.get("failed") or 0),
            "counts": result.get("counts") or {},
            "backfill": backfill,
        })
    except Exception:
        logger.exception("External catalog indexer worker batch failed")
        return jsonify({"status": "error", "message": "Indexer batch failed"}), 500


def _catalog_worker_request_is_authorized() -> bool:
    expected_token = _setting("FX_INDEXER_WORKER_TOKEN", "")
    return worker_token_is_valid(
        request.headers.get("Authorization", ""),
        expected_token,
    )


def _catalog_worker_lease_is_active(row) -> bool:
    raw_lease = row["lease_until"] if row and "lease_until" in row.keys() else None
    if not raw_lease:
        return False
    try:
        lease_until = datetime.fromisoformat(str(raw_lease))
        if lease_until.tzinfo is None:
            lease_until = lease_until.replace(tzinfo=timezone.utc)
        return lease_until > datetime.now(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return False


def _finish_external_catalog_index_job(media_id: int, reason: str, *, skip: bool = False) -> str:
    """Finish an externally claimed job without exposing its source identifiers."""
    with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
        row = catalog_conn.execute(
            "SELECT status, attempts, lease_until FROM catalog_index_jobs WHERE media_id=?",
            (int(media_id),),
        ).fetchone()
        if (
            not row
            or str(row["status"] or "") != "processing"
            or not _catalog_worker_lease_is_active(row)
        ):
            return "ignored"
        if skip:
            skip_catalog_index_job(catalog_conn, media_id, reason)
            state = "skipped"
        else:
            state = fail_catalog_index_job(
                catalog_conn, media_id, int(row["attempts"] or 0), reason
            )
        catalog_conn.commit()
        return state


@app.post("/api/internal/catalog/indexer/claim")
def catalog_indexer_external_worker_claim():
    """Lease one personal audio job for the GitHub-hosted Telegram downloader.

    The response is private and deliberately contains only the media ID, Telegram
    file ID, and optional stored size. It never includes owner identity or tags.
    """
    if not _catalog_worker_request_is_authorized():
        return jsonify({"status": "error", "message": "Not found"}), 404

    admin_ids = sorted(parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", "")))
    if not admin_ids:
        logger.error("External catalog worker has no configured catalog admin")
        return jsonify({"status": "error", "message": "Indexer admin is not configured"}), 503

    try:
        backfill = enqueue_catalog_indexer_backfill_for_worker(target_pending=20)
        # Discard stale/non-audio rows safely and return at most one usable job.
        for _ in range(10):
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                job = claim_next_catalog_index_job(catalog_conn, lease_seconds=600)
            if not job:
                with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                    counts = catalog_indexer_status(catalog_conn)
                response = jsonify({
                    "status": "ok",
                    "job": None,
                    "counts": counts,
                    "backfill": backfill,
                })
                response.headers["Cache-Control"] = "no-store"
                return response

            media_id = int(job["media_id"])
            with db_session() as legacy_conn:
                media = legacy_conn.execute(
                    """SELECT media_type, file_id, file_size_bytes
                         FROM tg_media WHERE id=? LIMIT 1""",
                    (media_id,),
                ).fetchone()

            reason = None
            if not media or str(media["media_type"] or "") != "tg_audio":
                reason = "MEDIA_NOT_FOUND_OR_NOT_AUDIO"
            elif not str(media["file_id"] or "").strip():
                reason = "TELEGRAM_FILE_ID_MISSING"
            elif int(media["file_size_bytes"] or 0) > MAX_INDEX_AUDIO_BYTES:
                reason = "FILE_EXCEEDS_20_MIB_LIMIT"

            if reason:
                _finish_external_catalog_index_job(
                    media_id, reason, skip=True
                )
                continue

            response = jsonify({
                "status": "ok",
                "job": {
                    "media_id": media_id,
                    "file_id": str(media["file_id"]),
                    "file_size_bytes": int(media["file_size_bytes"] or 0) or None,
                },
                "backfill": backfill,
            })
            response.headers["Cache-Control"] = "no-store"
            return response

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            counts = catalog_indexer_status(catalog_conn)
        response = jsonify({
            "status": "ok",
            "job": None,
            "counts": counts,
            "backfill": backfill,
        })
        response.headers["Cache-Control"] = "no-store"
        return response
    except Exception:
        logger.exception("External catalog job claim failed")
        return jsonify({"status": "error", "message": "Unable to claim catalog job"}), 500


@app.post("/api/internal/catalog/indexer/complete")
def catalog_indexer_external_worker_complete():
    """Accept an audio byte stream downloaded by the GitHub-hosted worker."""
    if not _catalog_worker_request_is_authorized():
        return jsonify({"status": "error", "message": "Not found"}), 404

    try:
        media_id = int(request.form.get("media_id") or 0)
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Invalid media id"}), 400
    if media_id <= 0:
        return jsonify({"status": "error", "message": "Invalid media id"}), 400

    audio_upload = request.files.get("audio")
    if audio_upload is None:
        return jsonify({"status": "error", "message": "Audio payload is missing"}), 400

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            job = catalog_conn.execute(
                "SELECT status, lease_until FROM catalog_index_jobs WHERE media_id=?",
                (media_id,),
            ).fetchone()
        if not job:
            return jsonify({"status": "error", "message": "Catalog job not found"}), 404
        if str(job["status"] or "") == "completed":
            return jsonify({"status": "ok", "result": "already_completed"})
        if str(job["status"] or "") != "processing" or not _catalog_worker_lease_is_active(job):
            return jsonify({"status": "error", "message": "Catalog job lease expired"}), 409

        audio_bytes = audio_upload.stream.read(MAX_INDEX_AUDIO_BYTES + 1)
        if not audio_bytes:
            return jsonify({"status": "error", "message": "Audio payload is empty"}), 400
        if len(audio_bytes) > MAX_INDEX_AUDIO_BYTES:
            _finish_external_catalog_index_job(
                media_id, "FILE_EXCEEDS_20_MIB_LIMIT", skip=True
            )
            return jsonify({"status": "ok", "result": "skipped", "reason": "FILE_TOO_LARGE"})

        with db_session() as legacy_conn:
            media = legacy_conn.execute(
                """SELECT media_type, file_name, title
                     FROM tg_media WHERE id=? LIMIT 1""",
                (media_id,),
            ).fetchone()

        if not media or str(media["media_type"] or "") != "tg_audio":
            _finish_external_catalog_index_job(
                media_id, "MEDIA_NOT_FOUND_OR_NOT_AUDIO", skip=True
            )
            return jsonify({"status": "ok", "result": "skipped"})

        try:
            metadata = extract_audio_metadata(
                audio_bytes,
                filename=str(media["file_name"] or media["title"] or ""),
            )
        except ValueError:
            _finish_external_catalog_index_job(
                media_id, "UNREADABLE_AUDIO_METADATA", skip=True
            )
            return jsonify({"status": "ok", "result": "skipped", "reason": "UNREADABLE_AUDIO"})

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            # Recheck the lease to avoid accepting a late upload after a retry
            # has already reclaimed the same queue item.
            current = catalog_conn.execute(
                "SELECT status, lease_until FROM catalog_index_jobs WHERE media_id=?",
                (media_id,),
            ).fetchone()
            if (
                not current
                or str(current["status"] or "") != "processing"
                or not _catalog_worker_lease_is_active(current)
            ):
                return jsonify({"status": "error", "message": "Catalog job lease expired"}), 409

            complete_catalog_index_job(catalog_conn, media_id, metadata)
            entities = build_catalog_entities_from_metadata(
                catalog_conn, media_id, metadata
            )
            if (
                str(metadata.get("title") or "").strip()
                and str(metadata.get("artist") or metadata.get("album_artist") or "").strip()
            ):
                enqueue_catalog_metadata_job(catalog_conn, media_id)
            counts = catalog_indexer_status(catalog_conn)

        return jsonify({
            "status": "ok",
            "result": "completed",
            "entity_build_status": entities.get("status"),
            "counts": counts,
        })
    except Exception:
        logger.exception("External catalog audio processing failed")
        state = _finish_external_catalog_index_job(
            media_id, "EXTERNAL_WORKER_PROCESSING_FAILED"
        )
        return jsonify({
            "status": "error",
            "message": "Catalog audio processing failed",
            "queue_state": state,
        }), 500


@app.post("/api/internal/catalog/indexer/fail")
def catalog_indexer_external_worker_fail():
    """Release a leased job after a Telegram download/transfer error."""
    if not _catalog_worker_request_is_authorized():
        return jsonify({"status": "error", "message": "Not found"}), 404

    payload = request.get_json(silent=True) or {}
    try:
        media_id = int(payload.get("media_id") or 0)
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Invalid media id"}), 400
    if media_id <= 0:
        return jsonify({"status": "error", "message": "Invalid media id"}), 400

    allowed_reasons = {
        "TELEGRAM_GETFILE_FAILED",
        "TELEGRAM_DOWNLOAD_FAILED",
        "WORKER_TRANSFER_FAILED",
        "FILE_EXCEEDS_20_MIB_LIMIT",
    }
    reason = str(payload.get("reason") or "WORKER_TRANSFER_FAILED")
    if reason not in allowed_reasons:
        reason = "WORKER_TRANSFER_FAILED"

    state = _finish_external_catalog_index_job(
        media_id,
        reason,
        skip=(reason == "FILE_EXCEEDS_20_MIB_LIMIT"),
    )
    return jsonify({"status": "ok", "queue_state": state})


@app.post("/api/internal/catalog/metadata/enrich")
def catalog_metadata_enrichment_worker_process():
    """Run a bounded provider-enrichment batch using the dedicated worker token."""
    expected_token = _setting("FX_INDEXER_WORKER_TOKEN", "")
    if not worker_token_is_valid(request.headers.get("Authorization", ""), expected_token):
        return jsonify({"status": "error", "message": "Not found"}), 404

    payload = request.get_json(silent=True) or {}
    try:
        limit = max(1, min(int(payload.get("limit") or 2), 2))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Invalid batch limit"}), 400

    try:
        from backend.catalog_metadata_worker import process_catalog_metadata_enrichment_batch

        result = process_catalog_metadata_enrichment_batch(
            db_path=CATALOG_DB_PATH,
            limit=limit,
            proxies=HTTP_PROXIES,
            itunes_country=str(_setting("FX_ITUNES_COUNTRY", "US") or "US"),
        )
        return jsonify({
            "status": "ok",
            "processed": int(result.get("processed") or 0),
            "skipped": int(result.get("skipped") or 0),
            "failed": int(result.get("failed") or 0),
            "counts": result.get("counts") or {},
        })
    except Exception:
        logger.exception("External catalog metadata enrichment worker batch failed")
        return jsonify({"status": "error", "message": "Metadata enrichment failed"}), 500


@app.post("/api/internal/catalog/popular-artists/process")
def popular_artists_seed_worker_process():
    """Process a bounded slice of the durable artist queue from GitHub Actions."""
    expected_token = _setting("FX_INDEXER_WORKER_TOKEN", "")
    if not worker_token_is_valid(request.headers.get("Authorization", ""), expected_token):
        return jsonify({"status": "error", "message": "Not found"}), 404

    payload = request.get_json(silent=True) or {}
    try:
        limit = max(1, min(int(payload.get("limit") or 1), 3))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"status": "error", "message": "Invalid batch limit"}), 400

    try:
        from backend.catalog_popular_artists import process_popular_artist_seed_queue

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            result = process_popular_artist_seed_queue(
                catalog_conn,
                limit=limit,
                proxies=HTTP_PROXIES,
            )
        return jsonify({"status": "ok", **result})
    except Exception:
        logger.exception("Popular artist background worker failed")
        return jsonify({"status": "error", "message": "Popular artist worker failed"}), 500


@app.get("/api/catalog/admin/incoming-media")
@require_telegram_user
def list_catalog_incoming_media():
    """List unlinked audio submitted to this bot from all Telegram users/chats."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к управлению каталогом"}), 403

    query = (request.args.get("q") or "").strip()[:120].casefold()
    try:
        limit = max(1, min(int(request.args.get("limit", 50)), 100))
        offset = max(0, min(int(request.args.get("offset", 0)), 1_000_000))
    except ValueError:
        return jsonify({"status": "error", "message": "Некорректная пагинация"}), 400

    try:
        # This is an admin intake view across bot-received sources, not a user's
        # personal library endpoint. Owner identity remains in tg_media.user_id.
        with db_session() as legacy_conn:
            rows = legacy_conn.execute(
                """SELECT id, user_id, media_type, title, artist, file_id,
                          cover_url, thumb_file_id, thumb_file_path, cover_source, created_at,
                          file_unique_id, file_name, mime_type, duration_seconds, file_size_bytes,
                          source_chat_id, source_chat_type, source_chat_title, source_message_id,
                          source_user_id, source_username, source_display_name, telegram_update_id
                   FROM tg_media
                   WHERE media_type='tg_audio'
                   ORDER BY id DESC"""
            ).fetchall()

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            sources = catalog_conn.execute(
                """SELECT provider, external_source_id, telegram_file_id
                   FROM audio_sources WHERE source_type='telegram'"""
            ).fetchall()
            catalog_tracks = catalog_conn.execute("SELECT COUNT(*) FROM tracks").fetchone()[0]
            catalog_rows = [
                dict(item) for item in catalog_conn.execute(
                    """SELECT t.public_id, t.title,
                              (SELECT a.name FROM track_artists ta
                                 JOIN artists a ON a.id=ta.artist_id
                                WHERE ta.track_id=t.id AND ta.role='primary'
                                ORDER BY ta.position, a.name COLLATE NOCASE LIMIT 1) AS primary_artist,
                              (SELECT group_concat(a.name, ', ')
                                 FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                                WHERE ta.track_id=t.id) AS artist_names
                       FROM tracks t"""
                ).fetchall()
            ]

            imported_media_ids = set()
            for source in sources:
                provider = str(source["provider"] or "")
                reference = str(source["external_source_id"] or "")
                if provider == "fx_legacy_tg_media" and reference.isdigit():
                    imported_media_ids.add(int(reference))
                elif provider == "FX Personal Media" and reference.startswith("fx-tg-media:"):
                    try:
                        imported_media_ids.add(int(reference.split(":", 1)[1]))
                    except (TypeError, ValueError):
                        pass

            pending = []
            for row in rows:
                media_id = int(row["id"])
                if media_id in imported_media_ids:
                    continue

                title = str(row["title"] or "").strip()
                artist = str(row["artist"] or "").strip()
                searchable = " ".join((
                    title,
                    artist,
                    str(row["user_id"] or ""),
                    str(row["source_username"] or ""),
                    str(row["source_display_name"] or ""),
                    str(row["source_chat_title"] or ""),
                    str(row["file_name"] or ""),
                )).casefold()
                if query and query not in searchable:
                    continue

                pending.append({
                    "id": media_id,
                    "title": title or "Без названия",
                    "artist": artist if _meaningful_cover_artist(artist) else "",
                    "created_at": row["created_at"],
                    "cover_small": _personal_media_cover_url(row, g.telegram_user_id),
                    "cover_source": row["cover_source"] or "",
                    "has_embedded_cover": bool(_embedded_media_cover_path(media_id)),
                    "owner_telegram_id": str(row["user_id"] or ""),
                    "source_chat_id": str(row["source_chat_id"] or ""),
                    "source_chat_type": str(row["source_chat_type"] or ""),
                    "source_chat_title": str(row["source_chat_title"] or ""),
                    "source_message_id": str(row["source_message_id"] or ""),
                    "source_user_id": str(row["source_user_id"] or ""),
                    "source_username": str(row["source_username"] or ""),
                    "source_display_name": str(row["source_display_name"] or ""),
                    "source_label": _catalog_search_source_label(row),
                    "file_name": str(row["file_name"] or ""),
                    "mime_type": str(row["mime_type"] or ""),
                    "duration_seconds": int(row["duration_seconds"]) if row["duration_seconds"] else None,
                    "file_size_bytes": int(row["file_size_bytes"]) if row["file_size_bytes"] else None,
                    "matches": _catalog_admin_media_matches(title, artist, catalog_rows),
                })

        total = len(pending)
        return jsonify({
            "status": "ok",
            "total": total,
            "limit": limit,
            "offset": offset,
            "catalog_tracks": int(catalog_tracks),
            "items": pending[offset:offset + limit],
        })
    except sqlite3.Error:
        logger.exception("Catalog global incoming media query failed for admin %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось получить новые поступления"}), 500
    except Exception:
        logger.exception("Catalog global incoming media preparation failed")
        return jsonify({"status": "error", "message": "Не удалось подготовить новые поступления"}), 500


@app.get("/api/catalog/admin/media-search")
@require_telegram_user
def search_catalog_admin_media():
    """Search bot-received Telegram audio for the catalog admin's own workflow.

    This endpoint is intentionally admin-only: it does not publish other users'
    personal Telegram uploads into the general search experience.
    """
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к поиску поступлений"}), 403

    query = (request.args.get("q") or "").strip()[:120]
    if len(query) < 2:
        return jsonify({"status": "ok", "total": 0, "items": []})

    try:
        with db_session() as legacy_conn:
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                rows = search_incoming_audio_rows(
                    legacy_conn, catalog_conn, query, limit=60
                )

        items = []
        for row in rows:
            catalog = row.get("catalog") or {}
            catalog_title = str(catalog.get("title") or "").strip()
            catalog_artist = str(catalog.get("artist_names") or "").strip()
            catalog_artwork = _valid_external_cover(catalog.get("artwork_url"))
            fallback_cover = _valid_external_cover(row.get("cover_url"))
            cover_small = catalog_artwork or _personal_media_cover_url(row, g.telegram_user_id)
            if not cover_small:
                cover_small = fallback_cover

            duration_seconds = None
            if catalog.get("duration_ms") is not None:
                duration_seconds = max(0, int(catalog["duration_ms"])) / 1000
            elif row.get("duration_seconds") is not None:
                duration_seconds = max(0, int(row["duration_seconds"]))

        items.append({
                "id": int(row["id"]),
                "incoming_media_id": int(row["id"]),
                "type": "fx_incoming",
                "title": catalog_title or str(row.get("title") or row.get("file_name") or "Без названия"),
                "file_name": str(row.get("file_name") or ""),
                "artist": catalog_artist or (
                    str(row.get("artist") or "")
                    if _meaningful_cover_artist(row.get("artist")) else ""
                ),
                "duration": duration_seconds,
                "cover_small": cover_small,
                "cover_large": catalog_artwork or fallback_cover or cover_small,
                "source_label": _incoming_media_source_label(row),
                "created_at": row.get("created_at"),
                "is_catalogued": bool(catalog.get("public_id")),
                "catalog_track_public_id": catalog.get("public_id"),
            })

        return jsonify({"status": "ok", "total": len(items), "items": items})
    except Exception:
        logger.exception("Catalog admin media search failed for admin %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось выполнить поиск поступлений"}), 500


@app.get("/api/catalog/admin/incoming-media/<int:media_id>/stream-url")
@require_telegram_user
def create_incoming_media_stream_url(media_id: int):
    """Mint a short-lived stream URL for an admin-reviewed Telegram intake item."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к прослушиванию поступлений"}), 403
    if media_id <= 0:
        return jsonify({"status": "error", "message": "Некорректный ID поступления"}), 400

    try:
        with db_session() as conn:
            row = conn.execute(
                """SELECT id, media_type, file_id
                   FROM tg_media WHERE id=? LIMIT 1""",
                (media_id,),
            ).fetchone()
        if not row:
            return jsonify({"status": "error", "message": "Поступление не найдено"}), 404
        if str(row["media_type"] or "") != "tg_audio" or not str(row["file_id"] or "").strip():
            return jsonify({"status": "error", "message": "У поступления нет доступного аудиоисточника"}), 409

        token = _stream_token("stream", media_id, g.telegram_user_id)
        stream_url = (
            request.url_root.rstrip("/")
            + "/api/stream/"
            + str(media_id)
            + "?token="
            + token
        )
        return jsonify({"status": "ok", "url": stream_url})
    except Exception:
        logger.exception("Catalog incoming media stream URL creation failed for media %s", media_id)
        return jsonify({"status": "error", "message": "Не удалось подготовить прослушивание"}), 500


@app.post("/api/catalog/admin/incoming-media/<int:media_id>/import")
@require_telegram_user
def import_catalog_incoming_media(media_id: int):
    """Create a review draft or attach a new personal audio source to an existing track."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к управлению каталогом"}), 403
    if media_id <= 0:
        return jsonify({"status": "error", "message": "Некорректный ID медиатеки"}), 400

    data = request.get_json(silent=True) or {}
    target_public_id = str(data.get("target_track_public_id") or "").strip()
    force_new = data.get("force_new") is True
    try:
        with db_session() as legacy_conn:
            media = legacy_conn.execute(
                """SELECT id, user_id, media_type, title, artist, file_id, cover_url
                   FROM tg_media WHERE id=? LIMIT 1""",
                (media_id,),
            ).fetchone()
        if not media:
            return jsonify({"status": "error", "message": "Аудиозапись не найдена среди поступлений боту"}), 404
        if str(media["media_type"] or "") != "tg_audio":
            return jsonify({"status": "error", "message": "В каталог можно добавить только аудио"}), 400

        title = str(media["title"] or "").strip()
        artist = str(media["artist"] or "").strip()
        file_id = str(media["file_id"] or "").strip()
        if not file_id:
            return jsonify({"status": "error", "message": "У аудиозаписи отсутствует Telegram file ID"}), 409
        if not title:
            title = "Без названия · Telegram #" + str(media_id)

        reference = "fx-tg-media:{}".format(media_id)
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            catalog_conn.execute("BEGIN IMMEDIATE")
            existing_personal = catalog_conn.execute(
                """SELECT t.public_id, t.title
                   FROM audio_sources s JOIN tracks t ON t.id=s.track_id
                   WHERE s.provider='FX Personal Media' AND s.external_source_id=?""",
                (reference,),
            ).fetchone()
            if existing_personal:
                return jsonify({
                    "status": "error",
                    "message": "Эта запись уже присутствует в каталоге: {}".format(existing_personal["title"]),
                    "track_public_id": existing_personal["public_id"],
                    "already_imported": True,
                }), 409

            existing_file = catalog_conn.execute(
                """SELECT t.public_id, t.title
                   FROM audio_sources s JOIN tracks t ON t.id=s.track_id
                   WHERE s.source_type='telegram' AND s.telegram_file_id=?
                   ORDER BY s.id LIMIT 1""",
                (file_id,),
            ).fetchone()
            if existing_file and (
                not target_public_id or str(existing_file["public_id"]) != target_public_id
            ):
                return jsonify({
                    "status": "error",
                    "message": "Этот Telegram-файл уже прикреплён к другому источнику каталога: {}".format(existing_file["title"]),
                    "track_public_id": existing_file["public_id"],
                }), 409

            matches = _catalog_admin_media_matches(title, artist, catalog_conn=catalog_conn)
            if not target_public_id and matches and not force_new:
                return jsonify({
                    "status": "error",
                    "code": "POSSIBLE_DUPLICATE",
                    "message": "Найден похожий трек. Выбери существующую запись или подтверди создание отдельного черновика.",
                    "matches": matches,
                }), 409

            created_track = False
            if target_public_id:
                target = catalog_conn.execute(
                    "SELECT id, public_id, title FROM tracks WHERE public_id=?",
                    (target_public_id,),
                ).fetchone()
                if not target:
                    return jsonify({"status": "error", "message": "Выбранный трек каталога не найден"}), 404
                track_id = int(target["id"])
                target_public_id = str(target["public_id"])
            else:
                artist_id = None
                clean_artist = _meaningful_cover_artist(artist)
                if clean_artist:
                    normalized_artist = _normalise_cover_text(clean_artist)
                    artist_rows = catalog_conn.execute("SELECT id, name FROM artists").fetchall()
                    artist_matches = [
                        int(row["id"]) for row in artist_rows
                        if _normalise_cover_text(row["name"]) == normalized_artist
                    ]
                    if len(artist_matches) > 1:
                        return jsonify({
                            "status": "error",
                            "message": "В каталоге есть несколько исполнителей с таким именем. Сначала выбери правильного вручную.",
                        }), 409
                    if artist_matches:
                        artist_id = artist_matches[0]
                    else:
                        artist_cursor = catalog_conn.execute(
                            """INSERT INTO artists (public_id, name, artist_type, verification_status)
                               VALUES (?, ?, 'unknown', 'needs_review')""",
                            (str(uuid.uuid4()), clean_artist),
                        )
                        artist_id = int(artist_cursor.lastrowid)

                public_id = str(uuid.uuid4())
                track_cursor = catalog_conn.execute(
                    """INSERT INTO tracks
                       (public_id, title, version_type, notes, verification_status)
                       VALUES (?, ?, 'other', ?, 'needs_review')""",
                    (
                        public_id,
                        title,
                        "Черновик автоматически создан из аудиозаписи, полученной ботом. "
                        "Проверь название, исполнителя, тип версии и обложку перед подтверждением.",
                    ),
                )
                track_id = int(track_cursor.lastrowid)
                target_public_id = public_id
                created_track = True
                if artist_id is not None:
                    catalog_conn.execute(
                        "INSERT INTO track_artists (track_id, artist_id, role, position) VALUES (?, ?, 'primary', 0)",
                        (track_id, artist_id),
                    )

            catalog_conn.execute(
                """INSERT INTO audio_sources
                   (public_id, track_id, source_type, provider, external_source_id,
                    telegram_file_id, mime_type, availability_status, rights_status, rights_note)
                   VALUES (?, ?, 'telegram', 'FX Personal Media', ?, ?, NULL,
                           'available', 'personal', ?)""",
                (
                    str(uuid.uuid4()), track_id, reference, file_id,
                    "Пользовательский аудиоисточник, полученный ботом из Telegram. Не является публичным источником; права на распространение не проверены.",
                ),
            )

            # Preserve a valid external cover already attached to this personal media row.
            artwork_url = _valid_external_cover(media["cover_url"])
            if artwork_url:
                current_art = catalog_conn.execute(
                    """SELECT 1 FROM track_artworks ta
                       WHERE ta.track_id=? AND ta.is_primary=1 LIMIT 1""",
                    (track_id,),
                ).fetchone()
                if not current_art:
                    artwork_id = int(catalog_conn.execute(
                        """INSERT INTO artwork_assets (public_id, source_url, provider, mime_type, rights_status)
                           VALUES (?, ?, 'FX Personal Media', 'image/jpeg', 'unknown')""",
                        (str(uuid.uuid4()), artwork_url),
                    ).lastrowid)
                    catalog_conn.execute(
                        """INSERT INTO track_artworks (track_id, artwork_id, is_primary, manually_set, position)
                           VALUES (?, ?, 1, 0, 0)""",
                        (track_id, artwork_id),
                    )

        return jsonify({
            "status": "ok",
            "media_id": media_id,
            "track_public_id": target_public_id,
            "created_track": created_track,
            "linked": True,
        }), 201
    except sqlite3.Error:
        logger.exception("Incoming Telegram media could not be added to catalog")
        return jsonify({"status": "error", "message": "Не удалось добавить аудиозапись в каталог"}), 500
    except Exception:
        logger.exception("Incoming Telegram media import failed")
        return jsonify({"status": "error", "message": "Не удалось обработать аудиозапись"}), 500


@app.get("/api/catalog/admin/personal-media")
@require_telegram_user
def list_catalog_personal_media():
    """Search the current admin's own Telegram audio library for an exact link."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к управлению каталогом"}), 403

    query = (request.args.get("q") or "").strip()[:120]
    track_public_id = (request.args.get("track_public_id") or "").strip()[:80]
    keys = sorted(expected_legacy_user_ids(g.telegram_user_id))
    placeholders = ",".join("?" for _ in keys)
    like = "%{}%".format(query)

    try:
        with db_session() as legacy_conn:
            rows = legacy_conn.execute(
                """SELECT id, media_type, title, artist, cover_url
                   FROM tg_media
                   WHERE user_id IN ({})
                     AND media_type='tg_audio'
                     AND (?='' OR title LIKE ? COLLATE NOCASE
                          OR COALESCE(artist,'') LIKE ? COLLATE NOCASE)
                   ORDER BY id DESC
                   LIMIT 30""".format(placeholders),
                (*keys, query, like, like),
            ).fetchall()

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            links = catalog_conn.execute(
                """SELECT s.external_source_id, t.public_id, t.title
                   FROM audio_sources s
                   JOIN tracks t ON t.id=s.track_id
                   WHERE s.provider='FX Personal Media'
                     AND s.external_source_id LIKE ?""",
                ("fx-tg-media:%",),
            ).fetchall()

        links_by_media_id = {}
        current_link = None
        for link in links:
            reference = str(link["external_source_id"] or "")
            prefix = "fx-tg-media:"
            if not reference.startswith(prefix):
                continue
            try:
                linked_media_id = int(reference[len(prefix):])
            except (TypeError, ValueError):
                continue
            link_data = {
                "public_id": link["public_id"],
                "title": link["title"],
            }
            links_by_media_id[linked_media_id] = link_data
            if track_public_id and str(link["public_id"]) == track_public_id:
                current_link = {"media_id": linked_media_id, **link_data}

        # Include the current link even when it does not match the typed search.
        current_media_row = None
        if current_link:
            with db_session() as legacy_conn:
                current_media_row = legacy_conn.execute(
                    """SELECT id, media_type, title, artist, cover_url
                       FROM tg_media
                       WHERE id=? AND user_id IN ({}) AND media_type='tg_audio'
                       LIMIT 1""".format(placeholders),
                    (current_link["media_id"], *keys),
                ).fetchone()

        def serialize_media(row):
            media_id = int(row["id"])
            linked_to = links_by_media_id.get(media_id)
            return {
                "id": media_id,
                "title": row["title"] or "Без названия",
                "artist": row["artist"] or "",
                "cover": _valid_external_cover(row["cover_url"]),
                "linked_track_public_id": linked_to["public_id"] if linked_to else None,
                "linked_track_title": linked_to["title"] if linked_to else None,
            }

        return jsonify({
            "status": "ok",
            "current_link": (
                {
                    "media_id": int(current_media_row["id"]),
                    "title": current_media_row["title"] or "Без названия",
                    "artist": current_media_row["artist"] or "",
                }
                if current_media_row else None
            ),
            "items": [serialize_media(row) for row in rows],
        })
    except sqlite3.Error:
        logger.exception("Catalog personal media search failed for admin %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось прочитать личную медиатеку"}), 500
    except Exception:
        logger.exception("Catalog personal media lookup failed")
        return jsonify({"status": "error", "message": "Не удалось подготовить список медиатеки"}), 500


@app.post("/api/catalog/admin/tracks/<public_id>/personal-media-link")
@require_telegram_user
def link_catalog_track_to_personal_media(public_id: str):
    """Attach one personal Telegram audio row to a canonical catalog track."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к управлению каталогом"}), 403

    data = request.get_json(silent=True) or {}
    try:
        media_id = int(data.get("media_id"))
        if media_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Некорректный ID трека медиатеки"}), 400

    keys = sorted(expected_legacy_user_ids(g.telegram_user_id))
    placeholders = ",".join("?" for _ in keys)
    try:
        with db_session() as legacy_conn:
            media = legacy_conn.execute(
                """SELECT id, media_type, title, artist, file_id
                   FROM tg_media
                   WHERE id=? AND user_id IN ({})
                   LIMIT 1""".format(placeholders),
                (media_id, *keys),
            ).fetchone()
        if not media:
            return jsonify({"status": "error", "message": "Трек не найден в вашей медиатеке"}), 404
        if str(media["media_type"] or "") != "tg_audio":
            return jsonify({"status": "error", "message": "Можно привязать только аудиотрек, не видео"}), 400
        file_id = str(media["file_id"] or "").strip()
        if not file_id:
            return jsonify({"status": "error", "message": "У записи медиатеки нет Telegram file ID"}), 409

        reference = _catalog_personal_media_reference(media_id)
        mime_type = "audio/mpeg"
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            track = catalog_conn.execute(
                "SELECT id, public_id FROM tracks WHERE public_id=?", (public_id,)
            ).fetchone()
            if not track:
                return jsonify({"status": "error", "message": "Трек каталога не найден"}), 404

            existing_link = catalog_conn.execute(
                """SELECT t.public_id, t.title
                   FROM audio_sources s JOIN tracks t ON t.id=s.track_id
                   WHERE s.provider='FX Personal Media' AND s.external_source_id=?""",
                (reference,),
            ).fetchone()
            if existing_link and str(existing_link["public_id"]) != str(public_id):
                return jsonify({
                    "status": "error",
                    "message": "Эта запись медиатеки уже привязана к каталогу: {}".format(existing_link["title"]),
                }), 409

            existing_source = catalog_conn.execute(
                """SELECT id FROM audio_sources
                   WHERE track_id=? AND provider='FX Personal Media'
                     AND source_type='telegram'
                   ORDER BY id LIMIT 1""",
                (int(track["id"]),),
            ).fetchone()
            if existing_source:
                catalog_conn.execute(
                    """UPDATE audio_sources
                       SET external_source_id=?, telegram_file_id=?, mime_type=?,
                           availability_status='available', rights_status='personal',
                           rights_note='Linked to this administrator personal media item',
                           updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                       WHERE id=?""",
                    (reference, file_id, mime_type, int(existing_source["id"])),
                )
                source_id = int(existing_source["id"])
            else:
                cursor = catalog_conn.execute(
                    """INSERT INTO audio_sources
                       (public_id, track_id, source_type, provider, external_source_id,
                        telegram_file_id, mime_type, availability_status, rights_status,
                        rights_note)
                       VALUES (?, ?, 'telegram', 'FX Personal Media', ?, ?, ?,
                               'available', 'personal',
                               'Linked to this administrator personal media item')""",
                    (str(uuid.uuid4()), int(track["id"]), reference, file_id, mime_type),
                )
                source_id = int(cursor.lastrowid)

        return jsonify({
            "status": "ok",
            "linked": True,
            "track_public_id": public_id,
            "media_id": media_id,
            "audio_source_id": source_id,
            "message": "Трек каталога связан с записью личной медиатеки",
        })
    except sqlite3.Error:
        logger.exception("Catalog personal media link failed for track %s", public_id)
        return jsonify({"status": "error", "message": "Не удалось сохранить связь с медиатекой"}), 500
    except Exception:
        logger.exception("Catalog personal media link failed for track %s", public_id)
        return jsonify({"status": "error", "message": "Не удалось привязать трек к медиатеке"}), 500


@app.delete("/api/catalog/admin/tracks/<public_id>/personal-media-link")
@require_telegram_user
def unlink_catalog_track_from_personal_media(public_id: str):
    """Remove only the catalog link; never delete the user's actual media item."""
    if not _catalog_admin_is_allowed(g.telegram_user_id):
        return jsonify({"status": "error", "message": "Нет доступа к управлению каталогом"}), 403

    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            track = catalog_conn.execute(
                "SELECT id FROM tracks WHERE public_id=?", (public_id,)
            ).fetchone()
            if not track:
                return jsonify({"status": "error", "message": "Трек каталога не найден"}), 404
            deleted = catalog_conn.execute(
                """DELETE FROM audio_sources
                   WHERE track_id=? AND provider='FX Personal Media'
                     AND external_source_id LIKE 'fx-tg-media:%'""",
                (int(track["id"]),),
            )
            if deleted.rowcount < 1:
                return jsonify({"status": "error", "message": "Для этого трека нет привязки к медиатеке"}), 404

        return jsonify({"status": "ok", "unlinked": True})
    except sqlite3.Error:
        logger.exception("Catalog personal media unlink failed for track %s", public_id)
        return jsonify({"status": "error", "message": "Не удалось убрать привязку"}), 500


def expected_legacy_user_ids(telegram_id: str) -> set:
    return {str(telegram_id), f"test_{telegram_id}"}


def ensure_requested_user_matches(user_id: str) -> bool:
    return str(user_id) in expected_legacy_user_ids(g.telegram_user_id)


def _normalise_backup_data(data: Any) -> Tuple[Optional[str], Optional[str]]:
    if data is None:
        return None, "Нет данных"
    try:
        if isinstance(data, str):
            parsed = json.loads(data)
        else:
            parsed = data
        if not isinstance(parsed, (dict, list)):
            return None, "Неверный формат данных"
        return json.dumps(parsed, ensure_ascii=False, separators=(",", ":")), None
    except (TypeError, ValueError, json.JSONDecodeError):
        return None, "Данные должны быть корректным JSON"


def _backup_row_for_user(conn: sqlite3.Connection, telegram_id: str):
    keys = [f"test_{telegram_id}", telegram_id]
    placeholders = ",".join("?" for _ in keys)
    return conn.execute(
        f"SELECT user_id, data FROM backups WHERE user_id IN ({placeholders}) "
        "ORDER BY CASE user_id WHEN ? THEN 0 ELSE 1 END LIMIT 1",
        (*keys, f"test_{telegram_id}"),
    ).fetchone()


@app.route("/health", methods=["GET"])
def health():
    try:
        with db_session() as conn:
            pending = conn.execute("SELECT COUNT(*) FROM telegram_outbox WHERE status='pending'").fetchone()[0]
            uncertain = conn.execute("SELECT COUNT(*) FROM telegram_outbox WHERE status='uncertain'").fetchone()[0]
    except sqlite3.Error:
        pending, uncertain = None, None
    return jsonify({
        "status": "ok",
        "db_schema": DB_SCHEMA_VERSION,
        "telegram_outbox_pending": pending,
        "telegram_outbox_uncertain": uncertain,
    })


@app.route("/api/save", methods=["POST"])
@require_telegram_user
def save_backup():
    req_data = request.get_json(silent=True) or {}
    if not isinstance(req_data, dict):
        return jsonify({"status": "error", "message": "Ожидается JSON-объект"}), 400

    supplied_user_id = req_data.get("user_id")
    if supplied_user_id and not ensure_requested_user_matches(str(supplied_user_id)):
        return jsonify({"status": "error", "code": "USER_MISMATCH", "message": "ID пользователя не совпадает"}), 403

    data_text, error = _normalise_backup_data(req_data.get("data"))
    if error:
        return jsonify({"status": "error", "message": error}), 400
    if len(data_text.encode("utf-8")) > 4 * 1024 * 1024:
        return jsonify({"status": "error", "message": "Резервная копия слишком большая"}), 413

    legacy_key = f"test_{g.telegram_user_id}"
    now = utc_now()
    try:
        with db_session() as conn:
            conn.execute(
                """INSERT INTO backups (user_id, data, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at""",
                (legacy_key, data_text, now),
            )
    except sqlite3.Error:
        logger.exception("Backup save failed for Telegram user %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось сохранить данные"}), 500

    return jsonify({"status": "ok", "message": "Сохранено", "updated_at": now})


@app.route("/api/get/<user_id>", methods=["GET"])
@require_telegram_user
def get_backup(user_id: str):
    if not ensure_requested_user_matches(user_id):
        return jsonify({"status": "error", "code": "USER_MISMATCH", "message": "ID пользователя не совпадает"}), 403

    try:
        with db_session() as conn:
            row = _backup_row_for_user(conn, g.telegram_user_id)
    except sqlite3.Error:
        logger.exception("Backup read failed for Telegram user %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось прочитать данные"}), 500

    if row:
        # Keep `data` as a JSON string for compatibility with the current app.js.
        # The updated client accepts both JSON strings and JSON objects.
        return jsonify({"status": "ok", "data": row["data"]})
    return jsonify({"status": "error", "message": "Не найдено"}), 404


def _retry_delay(attempt: int) -> float:
    """Short bounded delay for safe Telegram GET retries."""
    return min(0.6 * (2 ** max(0, attempt - 1)), 2.4)


def telegram_request(
    method: str,
    *,
    http_method="GET",
    params=None,
    json_body=None,
    stream=False,
    headers=None,
    timeout=(5, 12),
    max_attempts=None,
):
    """Call the Bot API. GET requests are retried; POST is not retried here."""
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not configured")

    method_upper = http_method.upper()
    request_fn = requests.post if method_upper == "POST" else requests.get
    attempts = max_attempts if max_attempts is not None else (TELEGRAM_GET_MAX_ATTEMPTS if method_upper == "GET" else 1)
    attempts = max(1, int(attempts))
    if TELEGRAM_GATEWAY_ENABLED:
        url = f"{TELEGRAM_GATEWAY_URL}/api/{method}"
        request_headers = dict(headers or {})
        request_headers["Authorization"] = f"Bearer {TELEGRAM_GATEWAY_SECRET}"
        # PythonAnywhere Free must use its allowlisted HTTPS proxy to reach workers.dev.
        request_proxies = {}
    else:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
        request_headers = headers
        request_proxies = HTTP_PROXIES
    transient_statuses = {429, 500, 502, 503, 504}

    for attempt in range(1, attempts + 1):
        try:
            response = request_fn(
                url,
                params=params,
                json=json_body,
                headers=request_headers,
                proxies=request_proxies,
                timeout=timeout,
                stream=stream,
            )
            if method_upper == "GET" and response.status_code in transient_statuses and attempt < attempts:
                status = response.status_code
                response.close()
                logger.warning("Telegram %s returned HTTP %s; retry %s/%s", method, status, attempt, attempts)
                time.sleep(_retry_delay(attempt))
                continue
            return response
        except requests.RequestException as exc:
            if method_upper != "GET" or attempt >= attempts:
                raise
            # Do not log the exception text: requests may include the bot-token URL.
            logger.warning("Telegram %s GET failed (%s); retry %s/%s", method, type(exc).__name__, attempt, attempts)
            time.sleep(_retry_delay(attempt))

    raise requests.RequestException(f"Telegram {method} request failed after retries")


def telegram_file_request(url: str, *, headers=None, stream=True, is_head=False, timeout=(6, 45), max_attempts=None):
    """Retry opening Telegram file URLs before response headers are returned."""
    attempts = max_attempts or TELEGRAM_FILE_MAX_ATTEMPTS
    request_fn = requests.head if is_head else requests.get
    if TELEGRAM_GATEWAY_ENABLED:
        url, headers = route_telegram_file_request(
            url,
            headers,
            bot_token=BOT_TOKEN,
            gateway_url=TELEGRAM_GATEWAY_URL,
            gateway_secret=TELEGRAM_GATEWAY_SECRET,
        )
        # Keep PythonAnywhere's allowlisted HTTPS proxy for the workers.dev host.
        request_proxies = {}
    else:
        request_proxies = HTTP_PROXIES
    transient_statuses = {429, 500, 502, 503, 504}

    for attempt in range(1, attempts + 1):
        try:
            response = request_fn(
                url,
                headers=headers,
                proxies=request_proxies,
                timeout=timeout,
                stream=(stream and not is_head),
            )
            if response.status_code in transient_statuses and attempt < attempts:
                status = response.status_code
                response.close()
                logger.warning("Telegram file endpoint returned HTTP %s; retry %s/%s", status, attempt, attempts)
                time.sleep(_retry_delay(attempt))
                continue
            return response
        except requests.RequestException as exc:
            if attempt >= attempts:
                raise
            # Never log a traceback containing the Bot API file URL (it contains BOT_TOKEN).
            logger.warning("Telegram file connection failed (%s); retry %s/%s", type(exc).__name__, attempt, attempts)
            time.sleep(_retry_delay(attempt))

    raise requests.RequestException("Telegram file request failed after retries")


def fetch_tg_file_path(file_id: str, *, attempts: int = TELEGRAM_GET_MAX_ATTEMPTS) -> Optional[str]:
    if not file_id:
        return None
    try:
        response = telegram_request(
            "getFile",
            params={"file_id": file_id},
            timeout=(5, 12),
            max_attempts=attempts,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("ok"):
            return payload["result"].get("file_path")
        logger.warning("Telegram getFile returned API error: %s", payload.get("description", "unknown"))
    except (requests.RequestException, ValueError, KeyError) as exc:
        # Avoid logger.exception here because the exception URL may contain BOT_TOKEN.
        logger.warning("Telegram getFile failed (%s)", type(exc).__name__)
    return None


def _outbox_next_time(delay_seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=max(1, delay_seconds))).isoformat(timespec="seconds")


def _outbox_backoff_seconds(attempts: int) -> int:
    return min(30 * (2 ** max(0, attempts - 1)), 3600)


def _update_outbox_after_failure(outbox_id: int, attempts: int, error_code: str, *, retry_after=None, uncertain=False) -> str:
    if uncertain:
        status = "uncertain"
        next_attempt = utc_now()
    elif attempts >= OUTBOX_MAX_ATTEMPTS:
        status = "failed"
        next_attempt = utc_now()
    else:
        status = "pending"
        delay = int(retry_after) if retry_after else _outbox_backoff_seconds(attempts)
        next_attempt = _outbox_next_time(min(max(delay, 1), 86400))

    with db_session() as conn:
        conn.execute(
            """UPDATE telegram_outbox
               SET status=?, next_attempt_at=?, last_error=?, lease_until=NULL
               WHERE id=?""",
            (status, next_attempt, str(error_code)[:240], outbox_id),
        )
    logger.warning("Telegram outbox item %s is %s (attempt %s/%s; %s)", outbox_id, status, attempts, OUTBOX_MAX_ATTEMPTS, error_code)
    return status


def _deliver_outbox_item(outbox_id: int, *, force=False) -> str:
    now = utc_now()
    lease_until = _outbox_next_time(OUTBOX_LEASE_SECONDS)

    # Claim the row atomically so a web request and a scheduled worker do not
    # normally send the same message at the same time.
    with db_session() as conn:
        row = conn.execute(
            """SELECT * FROM telegram_outbox
               WHERE id=? AND (
                   (status='pending' AND (?=1 OR next_attempt_at<=?))
                   OR (status='sending' AND lease_until IS NOT NULL AND lease_until<=?)
               )""",
            (outbox_id, 1 if force else 0, now, now),
        ).fetchone()
        if not row:
            return "not_due"
        attempts = int(row["attempts"] or 0) + 1
        conn.execute(
            """UPDATE telegram_outbox
               SET status='sending', attempts=?, last_attempt_at=?, lease_until=?
               WHERE id=?""",
            (attempts, now, lease_until, outbox_id),
        )
        chat_id = row["chat_id"]
        fallback_chat_id = row["fallback_chat_id"] if "fallback_chat_id" in row.keys() else None
        message_text = row["text"]
        reply_markup_json = row["reply_markup_json"] if "reply_markup_json" in row.keys() else None

    if not BOT_TOKEN:
        return _update_outbox_after_failure(outbox_id, attempts, "BOT_TOKEN_NOT_CONFIGURED")

    try:
        message_payload = {"chat_id": chat_id, "text": message_text}
        if reply_markup_json:
            try:
                reply_markup = json.loads(reply_markup_json)
                if isinstance(reply_markup, dict):
                    message_payload["reply_markup"] = reply_markup
            except (TypeError, ValueError):
                logger.warning("Telegram outbox item %s has invalid reply markup", outbox_id)
                return _update_outbox_after_failure(outbox_id, attempts, "INVALID_REPLY_MARKUP")
        response = telegram_request(
            "sendMessage",
            http_method="POST",
            json_body=message_payload,
            timeout=(4, 8),
            max_attempts=1,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {}

        if response.ok and payload.get("ok"):
            with db_session() as conn:
                conn.execute(
                    """UPDATE telegram_outbox
                       SET status='sent', sent_at=?, last_error=NULL, lease_until=NULL
                       WHERE id=?""",
                    (utc_now(), outbox_id),
                )
            logger.info("Telegram outbox item %s sent", outbox_id)
            return "sent"

        status_code = response.status_code
        description = payload.get("description") or f"HTTP_{status_code}"
        if status_code in (400, 403, 404) and fallback_chat_id and str(fallback_chat_id) != str(chat_id):
            # Telegram cannot start a private chat with someone who never opened the bot.
            with db_session() as conn:
                conn.execute(
                    """UPDATE telegram_outbox
                       SET chat_id=?, fallback_chat_id=NULL, status='pending',
                           next_attempt_at=?, last_error=?, lease_until=NULL
                       WHERE id=?""",
                    (str(fallback_chat_id), utc_now(), "PRIVATE_DELIVERY_UNAVAILABLE: " + str(description)[:180], outbox_id),
                )
            logger.info("Telegram outbox item %s falling back to originating group", outbox_id)
            return _deliver_outbox_item(outbox_id, force=True)

        if status_code in (400, 401, 403, 404):
            with db_session() as conn:
                conn.execute(
                    """UPDATE telegram_outbox SET status='failed', last_error=?, lease_until=NULL WHERE id=?""",
                    (str(description)[:240], outbox_id),
                )
            logger.warning("Telegram outbox item %s permanently rejected (HTTP %s)", outbox_id, status_code)
            return "failed"

        retry_after = None
        if status_code == 429:
            retry_after = ((payload.get("parameters") or {}).get("retry_after"))
        return _update_outbox_after_failure(outbox_id, attempts, f"HTTP_{status_code}: {description}", retry_after=retry_after)

    except requests.exceptions.ReadTimeout:
        # Telegram may have accepted the message but the response was lost.
        # Do not auto-retry this ambiguous case, to avoid duplicate replies.
        return _update_outbox_after_failure(outbox_id, attempts, "READ_TIMEOUT_DELIVERY_UNKNOWN", uncertain=True)
    except (requests.exceptions.ProxyError, requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as exc:
        # A failed proxy CONNECT / connection means the request did not reach
        # Telegram; it is safe to retry later from the durable queue.
        return _update_outbox_after_failure(outbox_id, attempts, type(exc).__name__)
    except requests.RequestException as exc:
        return _update_outbox_after_failure(outbox_id, attempts, type(exc).__name__, uncertain=True)


def process_pending_telegram_outbox(*, limit: int = 20, force: bool = False, only_id: Optional[int] = None) -> Dict[str, int]:
    """Attempt delivery of due queued replies. Safe to run from a task or CLI worker."""
    now = utc_now()
    with db_session() as conn:
        if only_id is not None:
            rows = conn.execute("SELECT id FROM telegram_outbox WHERE id=?", (only_id,)).fetchall()
        else:
            if force:
                rows = conn.execute(
                    """SELECT id FROM telegram_outbox
                       WHERE status='pending' OR (status='sending' AND lease_until<=?)
                       ORDER BY id LIMIT ?""",
                    (now, max(1, min(int(limit), 100))),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT id FROM telegram_outbox
                       WHERE (status='pending' AND next_attempt_at<=?)
                          OR (status='sending' AND lease_until<=?)
                       ORDER BY id LIMIT ?""",
                    (now, now, max(1, min(int(limit), 100))),
                ).fetchall()

    counts = {"attempted": 0, "sent": 0, "pending": 0, "failed": 0, "uncertain": 0, "not_due": 0}
    for row in rows:
        result = _deliver_outbox_item(int(row["id"]), force=force or only_id is not None)
        counts["attempted"] += result != "not_due"
        if result in counts:
            counts[result] += 1
    return counts

def enqueue_tg_msg(chat_id: Any, text: str, *, fallback_chat_id: Any = None,
                   reply_markup: Optional[Dict[str, Any]] = None) -> Optional[int]:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN is not configured; Telegram reply was not queued")
        return None
    markup_json = json.dumps(reply_markup, ensure_ascii=False, separators=(",", ":")) if isinstance(reply_markup, dict) else None
    with db_session() as conn:
        cursor = conn.execute(
            """INSERT INTO telegram_outbox
               (chat_id, fallback_chat_id, text, reply_markup_json, status, attempts, created_at, next_attempt_at)
               VALUES (?, ?, ?, ?, 'pending', 0, ?, ?)""",
            (
                str(chat_id),
                str(fallback_chat_id) if fallback_chat_id is not None else None,
                str(text),
                markup_json,
                utc_now(),
                utc_now(),
            ),
        )
        outbox_id = int(cursor.lastrowid)
    logger.info("Telegram reply queued as outbox item %s", outbox_id)
    return outbox_id


def _stream_token(kind: str, media_id: int, telegram_id: str) -> str:
    return stream_signer.dumps({"kind": kind, "media_id": int(media_id), "telegram_id": telegram_id})


def _media_gateway_stream_url(
    media_id: int,
    telegram_id: str,
    file_id: Optional[str],
    file_path: Optional[str],
    media_type: str,
) -> Optional[str]:
    """Create a short-lived HMAC URL for the Cloudflare media gateway.

    The gateway receives only a Telegram file_id/path and signed claims. The
    Telegram bot token remains a secret on the server side (PythonAnywhere and
    Cloudflare Worker secrets); it is never included in the URL.
    """
    if not MEDIA_GATEWAY_ENABLED or not file_id:
        return None

    payload = {
        "v": 1,
        "mid": int(media_id),
        "uid": str(telegram_id),
        "fid": str(file_id),
        "fp": str(file_path or ""),
        "typ": str(media_type or "tg_audio"),
        "exp": int(time.time()) + STREAM_TOKEN_MAX_AGE_SECONDS,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload_part = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    signature = hmac.new(
        MEDIA_GATEWAY_SECRET.encode("utf-8"), payload_part.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{MEDIA_GATEWAY_URL}/stream/{int(media_id)}?p={payload_part}&s={signature}"


def _verify_stream_token(token: str, kind: str, media_id: int):
    try:
        payload = stream_signer.loads(token, max_age=STREAM_TOKEN_MAX_AGE_SECONDS)
        if payload.get("kind") != kind or int(payload.get("media_id", -1)) != int(media_id):
            return None
        telegram_id = str(payload.get("telegram_id") or "")
        if not telegram_id.isdigit():
            return None
        return telegram_id
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None


def _media_owner_matches(row, telegram_id: str) -> bool:
    return str(row["user_id"]) in expected_legacy_user_ids(telegram_id)


def _valid_external_cover(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    try:
        parsed = urlparse(str(url))
        if parsed.scheme != "https" or not parsed.netloc:
            return None
        host = (parsed.hostname or "").lower()
        if "telegram.org" in host or (BOT_TOKEN and BOT_TOKEN in str(url)):
            return None
        return str(url)
    except Exception:
        return None


def _normalise_cover_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    text = re.sub(r"\.(mp3|m4a|ogg|oga|wav|flac|aac|mp4|webm|mov|m4v)$", "", text)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _cover_similarity(left: Any, right: Any) -> float:
    a = _normalise_cover_text(left)
    b = _normalise_cover_text(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if len(a) >= 4 and (a in b or b in a):
        return 0.88
    return difflib.SequenceMatcher(None, a, b).ratio()


def _meaningful_cover_artist(artist: Any) -> str:
    value = str(artist or "").strip()
    placeholders = {"telegram", "видео тг", "видео telegram", "unknown", "неизвестный исполнитель"}
    return "" if value.casefold() in placeholders else value


def _cover_candidate_matches(title: str, artist: str, candidate_titles, candidate_artist: str) -> bool:
    title_score = max((_cover_similarity(title, item) for item in candidate_titles if item), default=0.0)
    expected_artist = _meaningful_cover_artist(artist)
    if expected_artist:
        artist_score = _cover_similarity(expected_artist, candidate_artist)
        return artist_score >= 0.72 and title_score >= 0.58
    return title_score >= 0.84


def _large_cover_from_itunes(title: str, artist: str):
    query = " ".join(part for part in (_meaningful_cover_artist(artist), title) if part)
    response = requests.get(
        "https://itunes.apple.com/search",
        params={"term": query, "media": "music", "entity": "song", "limit": 10},
        proxies=HTTP_PROXIES,
        timeout=COVER_SEARCH_TIMEOUT,
    )
    response.raise_for_status()
    for item in response.json().get("results", []):
        candidate_artist = item.get("artistName") or ""
        if not _cover_candidate_matches(
            title,
            artist,
            [item.get("trackName"), item.get("collectionName")],
            candidate_artist,
        ):
            continue
        artwork = item.get("artworkUrl600") or item.get("artworkUrl100") or ""
        if artwork:
            artwork = re.sub(r"\d+x\d+bb", "600x600bb", artwork)
            valid = _valid_external_cover(artwork)
            if valid:
                return valid
    return None


def _large_cover_from_deezer(title: str, artist: str):
    query = " ".join(part for part in (_meaningful_cover_artist(artist), title) if part)
    response = requests.get(
        "https://api.deezer.com/search/track",
        params={"q": query, "limit": 10},
        proxies=HTTP_PROXIES,
        timeout=COVER_SEARCH_TIMEOUT,
    )
    response.raise_for_status()
    for item in response.json().get("data", []):
        candidate_artist = (item.get("artist") or {}).get("name") or ""
        if not _cover_candidate_matches(title, artist, [item.get("title")], candidate_artist):
            continue
        album = item.get("album") or {}
        cover = album.get("cover_xl") or album.get("cover_big") or album.get("cover_medium") or ""
        valid = _valid_external_cover(cover)
        if valid:
            return valid
    return None


def _large_cover_from_musicbrainz(title: str, artist: str):
    safe_title = str(title or "").replace('"', " ").strip()
    query = f'recording:"{safe_title}"'
    expected_artist = _meaningful_cover_artist(artist)
    if expected_artist:
        query += f' AND artist:"{expected_artist.replace(chr(34), " ").strip()}"'
    response = requests.get(
        "https://musicbrainz.org/ws/2/recording/",
        params={"query": query, "fmt": "json", "limit": 8},
        headers={"User-Agent": "FXMusicPlayer/2.2 (cute1world@pythonanywhere.com)"},
        proxies=HTTP_PROXIES,
        timeout=COVER_SEARCH_TIMEOUT,
    )
    response.raise_for_status()
    for recording in response.json().get("recordings", []):
        credits = recording.get("artist-credit") or []
        candidate_artist = " ".join(
            str(part.get("name") or (part.get("artist") or {}).get("name") or "")
            for part in credits if isinstance(part, dict)
        ).strip()
        if not _cover_candidate_matches(title, artist, [recording.get("title")], candidate_artist):
            continue
        for release in recording.get("releases") or []:
            release_id = release.get("id")
            if release_id:
                return f"https://coverartarchive.org/release/{release_id}/front-500"
    return None


def _find_large_cover(title: str, artist: str):
    """Return (cover_url, source, any_provider_responded). Never download image bytes."""
    if len(_normalise_cover_text(title)) < 2:
        return None, None, True

    providers = (
        ("iTunes", _large_cover_from_itunes),
        ("Deezer", _large_cover_from_deezer),
        ("MusicBrainz / Cover Art Archive", _large_cover_from_musicbrainz),
    )
    any_provider_responded = False
    for source, lookup in providers:
        try:
            result = lookup(title, artist)
            any_provider_responded = True
            if result:
                return result, source, True
        except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
            # Do not log request URLs or response bodies; keep the token private.
            logger.warning("Large-cover lookup via %s failed (%s)", source, type(exc).__name__)
    return None, None, any_provider_responded


def _embedded_media_cover_path(media_id: int) -> Optional[Path]:
    try:
        safe_id = int(media_id)
        if safe_id <= 0:
            return None
    except (TypeError, ValueError):
        return None

    folder = BASE_DIR / "data" / "media_covers"
    for extension in ("jpg", "png", "webp", "gif", "bmp"):
        candidate = folder / "{}.{}".format(safe_id, extension)
        if candidate.is_file():
            return candidate
    return None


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
    """Download audio for an owner or catalog admin, without logging its tokenized URL."""
    file_id, file_path = _get_or_refresh_file_path(
        media_id, telegram_id, allow_catalog_admin=True
    )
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
            upstream = telegram_file_request(url, timeout=(8, 45), stream=True, max_attempts=1)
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
        if not row or not (
            _media_owner_matches(row, g.telegram_user_id)
            or _catalog_admin_is_allowed(g.telegram_user_id)
        ):
            return jsonify({"status": "error", "message": "Запись не найдена"}), 404

        force_personal_refresh = request.args.get("refresh") == "rename"
        existing_cover = _valid_external_cover(row["cover_url"])

        if force_personal_refresh and not _media_owner_matches(row, g.telegram_user_id):
            return jsonify({"status": "error", "message": "Обновлять обложку может только владелец трека"}), 403

        if existing_cover and not force_personal_refresh:
            return jsonify({
                "status": "ok", "cover_large": existing_cover,
                "source": row["cover_source"], "cached": True,
            })

        if row["media_type"] != "tg_audio":
            return jsonify({"status": "ok", "cover_large": None, "cached": True})

        lookup_title = row["title"] or ""
        lookup_artist = row["artist"] or ""
        if force_personal_refresh:
            with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                personal_override = load_personal_media_overrides(
                    catalog_conn,
                    owner_user_id=str(g.telegram_user_id),
                    media_ids=[int(media_id)],
                ).get(int(media_id), {})
            if personal_override.get("title_override") is not None:
                lookup_title = personal_override["title_override"]
            if personal_override.get("artist_override") is not None:
                lookup_artist = personal_override["artist_override"]
        else:
            embedded_path = _embedded_media_cover_path(media_id)
            if embedded_path:
                token = _stream_token("cover", media_id, g.telegram_user_id)
                embedded_url = request.url_root.rstrip("/") + "/api/media-cover/{}?token={}".format(media_id, token)
                return jsonify({"status": "ok", "cover_large": embedded_url, "source": "embedded", "cached": True})

            if MutagenFile is not None and not row["cover_embedded_checked_at"]:
                audio_bytes = _download_personal_audio_for_artwork(media_id, g.telegram_user_id)
                if audio_bytes:
                    artwork = extract_embedded_cover(audio_bytes)
                    saved_path = _save_embedded_media_cover(media_id, artwork) if artwork else None
                    with db_session() as conn:
                        conn.execute(
                            """UPDATE tg_media SET cover_embedded_checked_at=?,
                                      cover_source=CASE WHEN ? THEN 'embedded' ELSE cover_source END
                               WHERE id=?""",
                            (utc_now(), 1 if saved_path else 0, media_id),
                        )
                    if saved_path:
                        token = _stream_token("cover", media_id, g.telegram_user_id)
                        embedded_url = request.url_root.rstrip("/") + "/api/media-cover/{}?token={}".format(media_id, token)
                        return jsonify({"status": "ok", "cover_large": embedded_url, "source": "embedded", "cached": False})

            if _cover_lookup_recent(row["cover_checked_at"], row["cover_lookup_status"]):
                return jsonify({
                    "status": "ok", "cover_large": None,
                    "cached": True, "lookup_status": row["cover_lookup_status"],
                })

        cover_url, source, provider_responded = _find_large_cover(lookup_title, lookup_artist)
        status = "found" if cover_url else ("not_found" if provider_responded else "error")

        if force_personal_refresh:
            owner_ids = sorted(expected_legacy_user_ids(g.telegram_user_id))
            placeholders = ",".join("?" for _ in owner_ids)
            with db_session() as conn:
                if cover_url:
                    conn.execute(
                        """UPDATE tg_media
                           SET cover_url=?, cover_source=?, cover_checked_at=?, cover_lookup_status=?
                           WHERE id=? AND media_type='tg_audio' AND user_id IN ({})""".format(placeholders),
                        ("{}".format(cover_url), "personal_rename:" + str(source or "unknown"),
                         utc_now(), status, int(media_id), *owner_ids),
                    )
                else:
                    # Do not destroy a working cover when providers have no confident match.
                    conn.execute(
                        """UPDATE tg_media SET cover_checked_at=?, cover_lookup_status=?
                           WHERE id=? AND media_type='tg_audio' AND user_id IN ({})""".format(placeholders),
                        (utc_now(), status, int(media_id), *owner_ids),
                    )
            selected_cover = cover_url or existing_cover
            selected_source = ("personal_rename:" + str(source or "unknown")) if cover_url else row["cover_source"]
            return jsonify({
                "status": "ok", "cover_large": selected_cover,
                "source": selected_source, "cached": False,
                "lookup_status": status, "refreshed": bool(cover_url),
            })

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
                           duration_seconds, cover_url, thumb_file_id, thumb_file_path, cover_source,
                           COALESCE(library_hidden, 0) AS library_hidden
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
                          (SELECT a.public_id
                             FROM track_artists ta
                             JOIN artists a ON a.id=ta.artist_id
                            WHERE ta.track_id=t.id AND ta.role='primary'
                              AND a.visibility_status='public' AND a.verification_status='verified'
                            ORDER BY ta.position LIMIT 1) AS artist_public_id,
                          (SELECT r.public_id
                             FROM release_tracks rt
                             JOIN releases r ON r.id=rt.release_id
                            WHERE rt.track_id=t.id
                              AND r.visibility_status='public' AND r.verification_status='verified'
                            ORDER BY r.release_date DESC, r.id DESC LIMIT 1) AS release_public_id,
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

    personal_overrides_by_media = {}
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            personal_overrides_by_media = load_personal_media_overrides(
                catalog_conn,
                owner_user_id=str(g.telegram_user_id),
                media_ids=[int(row["id"]) for row in rows],
            )
    except Exception:
        logger.exception("Could not load personal media display overrides for user %s",
                         g.telegram_user_id)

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
                           cover_url=CASE
                               WHEN ? <> '' AND COALESCE(cover_source,'') NOT LIKE 'personal_rename:%'
                               THEN ? ELSE cover_url END,
                           cover_source=CASE
                               WHEN ? <> '' AND COALESCE(cover_source,'') NOT LIKE 'personal_rename:%'
                               THEN 'catalog' ELSE cover_source END
                       WHERE id=? AND user_id IN ({}) AND media_type='tg_audio'
                         AND (
                             (? <> '' AND COALESCE(title,'') <> ?)
                             OR (? <> '' AND COALESCE(artist,'') <> ?)
                             OR (? <> '' AND COALESCE(cover_url,'') <> ?
                                 AND COALESCE(cover_source,'') NOT LIKE 'personal_rename:%')
                             OR (? <> '' AND COALESCE(cover_source,'') <> 'catalog'
                                 AND COALESCE(cover_source,'') NOT LIKE 'personal_rename:%')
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
    playlist_items = []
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
        # A cover explicitly found after a personal rename takes priority for
        # this owner's track card, including over embedded Telegram artwork.
        personal_rename_cover = (
            _valid_external_cover(row["cover_url"])
            if str(row["cover_source"] or "").startswith("personal_rename:")
            else None
        )
        cover_small = personal_rename_cover
        if not cover_small and embedded_cover_url:
            cover_small = embedded_cover_url
        elif not cover_small and (row["thumb_file_id"] or row["thumb_file_path"]):
            cover_small = f"{base_url}/api/media-cover/{media_id}?token={cover_token}"
        elif not cover_small:
            # Older records without a Telegram thumbnail keep their saved external cover.
            cover_small = _valid_external_cover(row["cover_url"])
        cover_large = personal_rename_cover or _valid_external_cover(row["cover_url"]) or embedded_cover_url

        catalog_metadata = catalog_metadata_by_media.get(media_id)
        catalog_cover_used = False
        display_title = row["title"]
        display_artist = row["artist"] if _meaningful_cover_artist(row["artist"]) else ""
        display_duration = resolve_media_duration(row["duration_seconds"])
        catalog_track_public_id = None
        if catalog_metadata:
            if catalog_metadata.get("title"):
                display_title = catalog_metadata["title"]
            if catalog_metadata.get("artist_names"):
                display_artist = catalog_metadata["artist_names"]
            if catalog_metadata.get("duration_ms") is not None:
                display_duration = resolve_media_duration(
                    row["duration_seconds"],
                    catalog_metadata["duration_ms"],
                )
            catalog_artwork = _valid_external_cover(catalog_metadata.get("artwork_url"))
            if catalog_artwork:
                cover_small = catalog_artwork
                cover_large = catalog_artwork
                catalog_cover_used = True
            catalog_track_public_id = catalog_metadata.get("public_id")

        personal_override = personal_overrides_by_media.get(media_id) or {}
        if personal_override.get("title_override") is not None:
            display_title = personal_override["title_override"]
        if personal_override.get("artist_override") is not None:
            display_artist = personal_override["artist_override"]

        # Keep a manually refreshed cover attached to this personal media row,
        # without changing the linked public catalog release artwork.
        if personal_rename_cover:
            cover_small = personal_rename_cover
            cover_large = personal_rename_cover
            catalog_cover_used = False

        media_item = {
            "id": media_id,
            "type": row["media_type"],
            "title": display_title,
            "artist": display_artist,
            "duration": display_duration,
            "catalog_track_public_id": catalog_track_public_id,
            "catalog_artist_public_id": (catalog_metadata or {}).get("artist_public_id"),
            "catalog_release_public_id": (catalog_metadata or {}).get("release_public_id"),
            "file_id": row["file_id"],  # Legacy field; not used in stream URLs.
            "cover": cover_small,  # Backward-compatible small-cover field.
            "cover_small": cover_small,
            "cover_large": cover_large,
            "cover_source": row["cover_source"] if personal_rename_cover else ("catalog" if catalog_cover_used else ("embedded" if embedded_path else row["cover_source"])),
            "stream_url": stream_url,
        }
        if int(row["library_hidden"] or 0):
            playlist_items.append(media_item)
        else:
            items.append(media_item)

    return jsonify({"status": "ok", "items": items, "playlist_items": playlist_items})


@app.route("/api/tg_media/<user_id>/<int:media_id>/metadata", methods=["PATCH"])
@require_telegram_user
def update_tg_media_metadata(user_id: str, media_id: int):
    """Save an owner-only display rename without rewriting the uploaded audio."""
    if not ensure_requested_user_matches(user_id):
        return jsonify({"status": "error", "code": "USER_MISMATCH",
                        "message": "ID пользователя не совпадает"}), 403

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not ({"title", "artist"} & set(payload.keys())):
        return jsonify({"status": "error", "message": "Укажите название или исполнителя"}), 400

    try:
        title_value = normalize_override_text(
            payload.get("title"), field="title", max_length=300
        ) if "title" in payload else None
        artist_value = normalize_override_text(
            payload.get("artist"), field="artist", max_length=200
        ) if "artist" in payload else None
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    owner_ids = sorted(expected_legacy_user_ids(g.telegram_user_id))
    placeholders = ",".join("?" for _ in owner_ids)
    try:
        with db_session() as legacy_conn:
            media = legacy_conn.execute(
                """SELECT id FROM tg_media
                    WHERE id=? AND media_type='tg_audio'
                      AND user_id IN ({}) LIMIT 1""".format(placeholders),
                [int(media_id), *owner_ids],
            ).fetchone()
        if not media:
            return jsonify({"status": "error", "code": "MEDIA_NOT_FOUND",
                            "message": "Аудиотрек не найден в вашей медиатеке"}), 404

        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            existing_override = load_personal_media_overrides(
                catalog_conn,
                owner_user_id=str(g.telegram_user_id),
                media_ids=[int(media_id)],
            ).get(int(media_id), {})
            title_override = title_value if "title" in payload else existing_override.get("title_override")
            artist_override = artist_value if "artist" in payload else existing_override.get("artist_override")
            active = save_personal_media_override(
                catalog_conn,
                owner_user_id=str(g.telegram_user_id),
                media_id=int(media_id),
                title_override=title_override,
                artist_override=artist_override,
            )

        return jsonify({
            "status": "ok",
            "media_id": int(media_id),
            "override_active": bool(active),
        })
    except sqlite3.Error:
        logger.exception("Personal media metadata update failed for user %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось сохранить название трека"}), 500


@app.route("/api/tg_media/<user_id>/<int:media_id>/hide", methods=["POST"])
@require_telegram_user
def hide_tg_media_from_library(user_id: str, media_id: int):
    """Hide a Telegram media row from Media while keeping playlist playback available."""
    if not ensure_requested_user_matches(user_id):
        return jsonify({"status": "error", "code": "USER_MISMATCH",
                        "message": "ID пользователя не совпадает"}), 403

    try:
        with db_session() as conn:
            hidden = hide_personal_tg_media(
                conn, media_id, expected_legacy_user_ids(g.telegram_user_id)
            )
    except sqlite3.Error:
        logger.exception("Telegram media hide failed for user %s", g.telegram_user_id)
        return jsonify({"status": "error", "message": "Не удалось убрать трек из медиатеки"}), 500

    if not hidden:
        return jsonify({"status": "error", "code": "MEDIA_NOT_FOUND",
                        "message": "Трек не найден в вашей медиатеке"}), 404

    return jsonify({"status": "ok", "hidden_id": media_id})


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


def _get_or_refresh_file_path(media_id: int, telegram_id: str, *, allow_catalog_admin: bool = False):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM tg_media WHERE id=?", (media_id,)).fetchone()
        allowed = bool(row and _media_owner_matches(row, telegram_id))
        if row and allow_catalog_admin and _catalog_admin_is_allowed(telegram_id):
            allowed = True
        if not row or not allowed:
            return None, None
        file_id = row["file_id"]
        file_path = row["file_path"]

    if not file_path:
        file_path = fetch_tg_file_path(file_id)
        if file_path:
            with db_session() as conn:
                conn.execute("UPDATE tg_media SET file_path=? WHERE id=?", (file_path, media_id))
    return file_id, file_path


def _proxy_telegram_file(
    media_id: int,
    telegram_id: str,
    *,
    is_head: bool = False,
    allow_catalog_admin: bool = False,
):
    stream_started_at = time.monotonic()
    file_id, file_path = _get_or_refresh_file_path(
        media_id, telegram_id, allow_catalog_admin=allow_catalog_admin
    )
    if not file_id:
        return None, ("File not found", 404)
    if not file_path:
        return None, ("Telegram file path unavailable", 502)

    range_header = request.headers.get("Range")

    def make_request(path: str):
        if TELEGRAM_GATEWAY_ENABLED:
            url = f"{TELEGRAM_GATEWAY_URL}/file/{quote(path, safe='/')}"
            headers = {"Authorization": f"Bearer {TELEGRAM_GATEWAY_SECRET}"}
        else:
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

    upstream, error = _proxy_telegram_file(
        media_id,
        telegram_id,
        is_head=(request.method == "HEAD"),
        allow_catalog_admin=_catalog_admin_is_allowed(telegram_id),
    )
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
    if not row or not (
        _media_owner_matches(row, telegram_id)
        or _catalog_admin_is_allowed(telegram_id)
    ):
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
    callback_query = update.get("callback_query")
    if callback_query:
        callback_data = str(callback_query.get("data") or "")
        callback_id = callback_query.get("id")
        if callback_data.startswith("fxu|") and callback_id and BOT_TOKEN:
            try:
                telegram_request(
                    "answerCallbackQuery",
                    http_method="POST",
                    json_body={
                        "callback_query_id": str(callback_id),
                        "text": "Выбор отключён. Отправь трек ещё раз — он сразу добавится в «Медиа».",
                        "show_alert": True,
                    },
                    timeout=(3, 6),
                    max_attempts=1,
                )
            except requests.RequestException:
                logger.warning("Legacy upload callback acknowledgement failed")
        return jsonify({"ok": True})

    # Public-feed audio is accepted only from the one configured FX archive.
    # This bot does not ingest posts from arbitrary Telegram channels.
    channel_post = update.get("channel_post")
    if channel_post:
        archive_chat_id = str(_setting("FX_DISCOVERY_ARCHIVE_CHAT_ID", "") or "").strip()
        if archive_chat_id:
            try:
                with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
                    inserted_id = ingest_archive_channel_post(
                        catalog_conn, channel_post, archive_chat_id
                    )
                if inserted_id:
                    logger.info("Added Telegram archive audio to discovery feed: %s", inserted_id)
            except Exception:
                logger.exception("Could not ingest configured Telegram archive channel post")
        return jsonify({"ok": True})

    # Process only personal uploads in a private chat.
    msg = update.get("message")
    if not msg:
        return jsonify({"ok": True})

    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = str(chat.get("type") or "unknown").casefold()
    sender = msg.get("from") or {}
    source_user_id = sender.get("id") or None
    if not chat_id or chat_type != "private" or source_user_id is None:
        return jsonify({"ok": True})
    owner_user_id = str(source_user_id)

    # Notify the uploader directly when possible. For group uploads, fall back
    # to the same group only if Telegram refuses to open a private chat.
    reply_target, reply_fallback = telegram_reply_targets(
        chat_type=chat_type,
        chat_id=chat_id,
        sender_id=source_user_id,
    )

    def reply_to_uploader(message_text: str) -> None:
        if reply_target is not None:
            send_tg_msg(
                reply_target,
                message_text,
                fallback_chat_id=reply_fallback,
            )

    try:
        process_pending_telegram_outbox(limit=1, force=False)
    except sqlite3.Error:
        logger.exception("Telegram outbox recovery check failed")

    caption = (msg.get("caption") or "").strip()
    text_message = str(msg.get("text") or "").strip()
    if text_message:
        command = text_message.split(maxsplit=1)[0].split("@", 1)[0]
        if command in {"/start", "/help"}:
            reply_to_uploader(
                "👋 Бот FX на связи! Отправляй аудио в этот личный чат — оно сразу добавится "
                "в твою личную медиатеку «Медиа».\n\n"
                "Музыкальные теги будут поставлены в очередь обработки общего каталога FX. "
                "Добавить трек в плейлист можно уже внутри приложения.\n\n"
                "Аудиофайл и ссылка на воспроизведение останутся личными. "
                "Отправляй только файлы, которые имеешь право передать для обработки. "
                "Загрузка из групп и каналов не поддерживается."
            )
        elif command == "/cancel":
            reply_to_uploader(
                "Выбор назначения отключён: новые аудиофайлы сразу добавляются в «Медиа». "
                "Ненужный трек можно удалить в приложении."
            )
        return jsonify({"ok": True})

    media_type = None
    media_obj = None
    file_name = ""
    mime_type = ""
    title = ""
    artist = "Telegram"

    if msg.get("audio"):
        media_obj = msg["audio"]
        media_type = "tg_audio"
        title = media_obj.get("title") or media_obj.get("file_name") or caption or "Аудио из Telegram"
        artist = media_obj.get("performer") or "Telegram"
    elif msg.get("video"):
        media_obj = msg["video"]
        media_type = "tg_video"
        title = caption or media_obj.get("file_name") or "Видео из Telegram"
        artist = "Видео ТГ"
    elif msg.get("document"):
        media_obj = msg["document"]
        file_name = str(media_obj.get("file_name") or "")
        mime_type = str(media_obj.get("mime_type") or "").casefold()
        document_ext = Path(file_name).suffix.lower()
        if document_ext in VIDEO_EXTS or mime_type.startswith("video/"):
            media_type = "tg_video"
            title = caption or file_name or "Видео из Telegram"
            artist = "Видео ТГ"
        elif document_ext in AUDIO_EXTS or mime_type.startswith("audio/"):
            media_type = "tg_audio"
            title = caption or file_name or "Аудио из Telegram"
            artist = "Telegram"

    if not media_type or not media_obj:
        return jsonify({"ok": True})

    file_id = str(media_obj.get("file_id") or "").strip()
    file_unique_id = str(media_obj.get("file_unique_id") or "").strip()
    file_name = file_name or str(media_obj.get("file_name") or "")
    mime_type = mime_type or str(media_obj.get("mime_type") or "")
    try:
        file_size_bytes = int(media_obj.get("file_size") or 0)
    except (TypeError, ValueError, OverflowError):
        file_size_bytes = 0
    try:
        duration_value = media_obj.get("duration")
        duration_seconds = int(duration_value) if duration_value is not None else None
    except (TypeError, ValueError, OverflowError):
        duration_seconds = None

    if not file_id:
        return jsonify({"ok": True})

    if file_size_bytes > 20 * 1024 * 1024:
        reply_to_uploader(
            "❌ Файл больше 20 МБ. Стандартный облачный Telegram Bot API не позволяет боту скачать его через getFile. "
            "Запись не добавлена; отправь файл меньшего размера."
        )
        return jsonify({"ok": True})

    source_chat_id = str(chat_id)
    source_message_id = str(msg.get("message_id") or "")
    source_chat_title = (
        str(chat.get("title") or chat.get("username") or "").strip()
        or None
    )
    source_username = str(sender.get("username") or "").strip() or None
    source_display_name = " ".join(
        part for part in (
            str(sender.get("first_name") or "").strip(),
            str(sender.get("last_name") or "").strip(),
        ) if part
    ).strip() or None
    telegram_update_id = update.get("update_id")
    telegram_update_id = str(telegram_update_id) if telegram_update_id is not None else None

    # Ignore redelivered updates before any network calls.
    try:
        with db_session() as conn:
            if source_message_id:
                duplicate_message = conn.execute(
                    """SELECT id FROM tg_media
                       WHERE source_chat_id=? AND source_message_id=? LIMIT 1""",
                    (source_chat_id, source_message_id),
                ).fetchone()
            else:
                duplicate_message = None

            duplicate = find_user_media_duplicate(
                conn,
                user_id=owner_user_id,
                media_type=media_type,
                file_unique_id=file_unique_id,
                file_id=file_id,
                title=title,
                artist=artist,
                duration_seconds=duration_seconds,
                file_size_bytes=file_size_bytes,
            ) if media_type == "tg_audio" else None
    except sqlite3.Error:
        logger.exception("Could not check duplicate Telegram media for owner %s", owner_user_id)
        reply_to_uploader("❌ Не удалось проверить медиатеку. Попробуй отправить файл позже.")
        return jsonify({"ok": True})

    if duplicate_message:
        return jsonify({"ok": True, "duplicate_update": True})

    if duplicate and duplicate.get("match_type") == "exact":
        reply_to_uploader(
            "⏭️ Этот файл уже есть в твоей личной медиатеке: «{}» (ID {}).".format(
                duplicate.get("title") or title,
                duplicate.get("media_id"),
            )
        )
        return jsonify({"ok": True, "duplicate_media": True})

    media_thumb = media_obj.get("thumbnail") or media_obj.get("thumb") or {}
    thumb_file_id = media_thumb.get("file_id")
    # Audio rows are saved first with Telegram file_id. File paths and thumbnails
    # are optional and resolved lazily, so a temporary Bot API proxy failure
    # cannot prevent the upload from appearing in the user's Media library.
    if media_type == "tg_audio":
        thumb_file_path = None
        file_path = None
    else:
        thumb_file_path = fetch_tg_file_path(thumb_file_id, attempts=1) if thumb_file_id else None
        file_path = fetch_tg_file_path(file_id, attempts=1)

    try:
        with db_session() as conn:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO tg_media
                   (user_id, media_type, title, artist, file_id, file_path,
                    thumb_file_id, thumb_file_path, created_at,
                    file_unique_id, file_name, mime_type, duration_seconds, file_size_bytes,
                    source_chat_id, source_chat_type, source_chat_title, source_message_id,
                    source_user_id, source_username, source_display_name, telegram_update_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    owner_user_id,
                    media_type,
                    title,
                    artist,
                    file_id,
                    file_path,
                    thumb_file_id,
                    thumb_file_path,
                    utc_now(),
                    file_unique_id or None,
                    file_name or None,
                    mime_type or None,
                    duration_seconds,
                    file_size_bytes or None,
                    source_chat_id,
                    chat_type,
                    source_chat_title,
                    source_message_id or None,
                    str(source_user_id) if source_user_id is not None else None,
                    source_username,
                    source_display_name,
                    telegram_update_id,
                ),
            )
            inserted = cursor.rowcount == 1
            media_id = int(cursor.lastrowid) if inserted else None
    except sqlite3.Error:
        logger.exception("Could not save incoming Telegram media")
        reply_to_uploader("❌ Не удалось сохранить запись в медиатеку. Попробуй ещё раз.")
        return jsonify({"ok": True})

    if not inserted:
        reply_to_uploader("⏭️ Эта аудиозапись уже есть в твоей личной медиатеке. Новую копию не добавлял.")
        return jsonify({"ok": True, "duplicate_media": True})

    if media_type == "tg_audio":
        _enqueue_catalog_audio_index(media_id)
        # Best-effort path lookup after persistence. Failure leaves a valid Media
        # row; playback can resolve the path lazily when Telegram is reachable.
        resolved_file_path = fetch_tg_file_path(file_id, attempts=1)
        if resolved_file_path:
            try:
                with db_session() as conn:
                    conn.execute(
                        "UPDATE tg_media SET file_path=? WHERE id=? AND user_id=?",
                        (resolved_file_path, media_id, owner_user_id),
                    )
            except sqlite3.Error:
                logger.exception("Could not cache Telegram file path for media %s", media_id)

    icon = "🎬" if media_type == "tg_video" else "🎵"
    if duplicate and duplicate.get("match_type") == "possible":
        message_text = (
            "{} Добавлено в твою личную медиатеку: {} (ID {}). "
            "⚠️ Похоже, там уже есть похожая запись «{}» (ID {}), но файл отличается. "
            "Возможно, это другая версия, поэтому я сохранил оба варианта."
        ).format(
            icon, title, media_id,
            duplicate.get("title") or title,
            duplicate.get("media_id"),
        )
    else:
        message_text = "{} Добавлено в твою личную медиатеку: {} (ID {}).".format(icon, title, media_id)
    reply_to_uploader(message_text)
    return jsonify({"ok": True})




def send_tg_msg(chat_id: Any, text: str, *, fallback_chat_id: Any = None,
                reply_markup: Optional[Dict[str, Any]] = None) -> None:
    """Persist each reply before delivery, with an optional originating-group fallback."""
    try:
        outbox_id = enqueue_tg_msg(
            chat_id, text, fallback_chat_id=fallback_chat_id, reply_markup=reply_markup
        )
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