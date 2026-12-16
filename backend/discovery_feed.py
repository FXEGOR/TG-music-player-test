"""Shared, public music discovery feed.

Channel audio is accepted only from one explicitly configured archive chat.
Personal Telegram uploads are deliberately never copied into this public feed.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse


AUDIO_EXTENSIONS = {".mp3", ".m4a", ".ogg", ".oga", ".wav", ".flac", ".aac"}


def ensure_discovery_feed_schema(conn) -> None:
    """Create the additive feed table lazily; existing catalog tables are untouched."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS discovery_feed_tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT NOT NULL,
            message_id TEXT NOT NULL,
            telegram_file_id TEXT NOT NULL,
            telegram_file_unique_id TEXT,
            title TEXT NOT NULL,
            artist TEXT,
            duration_seconds INTEGER,
            mime_type TEXT,
            file_name TEXT,
            file_size_bytes INTEGER,
            source_label TEXT,
            source_url TEXT,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'public'
                CHECK (status IN ('public','hidden')),
            UNIQUE(chat_id, message_id)
        );
        CREATE INDEX IF NOT EXISTS idx_discovery_feed_created
            ON discovery_feed_tracks(status, created_at DESC, id DESC);
        CREATE INDEX IF NOT EXISTS idx_discovery_feed_file_unique
            ON discovery_feed_tracks(telegram_file_unique_id);
        """
    )


def _message_audio(message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    audio = message.get("audio")
    if isinstance(audio, dict):
        return audio
    document = message.get("document")
    if not isinstance(document, dict):
        return None
    filename = str(document.get("file_name") or "")
    mime_type = str(document.get("mime_type") or "").casefold()
    if PurePosixPath(filename).suffix.casefold() in AUDIO_EXTENSIONS or mime_type.startswith("audio/"):
        return document
    return None


def _source_details(message: Dict[str, Any], archive_chat: Dict[str, Any]):
    origin = message.get("forward_origin") or {}
    origin_chat = origin.get("chat") if isinstance(origin, dict) else None
    if not isinstance(origin_chat, dict):
        origin_chat = message.get("forward_from_chat")
    if not isinstance(origin_chat, dict):
        origin_chat = archive_chat

    username = str(origin_chat.get("username") or "").strip()
    title = str(origin_chat.get("title") or ("@" + username if username else "")).strip()
    origin_message_id = (
        origin.get("message_id") if isinstance(origin, dict)
        else message.get("forward_from_message_id")
    )
    source_url = None
    if username and origin_message_id:
        source_url = "https://t.me/{}/{}".format(username, int(origin_message_id))
    return title or "Telegram", source_url


def ingest_archive_channel_post(conn, message: Dict[str, Any], archive_chat_id: str) -> Optional[int]:
    """Store one audio post from the configured archive channel; return its row ID."""
    ensure_discovery_feed_schema(conn)
    if not isinstance(message, dict) or not str(archive_chat_id or "").strip():
        return None
    chat = message.get("chat") or {}
    chat_id = str(chat.get("id") or "").strip()
    if not chat_id or chat_id != str(archive_chat_id).strip():
        return None

    audio = _message_audio(message)
    if not audio:
        return None
    file_id = str(audio.get("file_id") or "").strip()
    if not file_id:
        return None
    try:
        file_size = int(audio.get("file_size") or 0)
    except (TypeError, ValueError, OverflowError):
        file_size = 0
    # The current Bot API file-download path used by this app has a 20 MiB limit.
    if file_size > 20 * 1024 * 1024:
        return None

    message_id = str(message.get("message_id") or "").strip()
    if not message_id:
        return None
    title = str(
        audio.get("title") or audio.get("file_name") or message.get("caption") or "Аудио из Telegram"
    ).strip()[:300]
    artist = str(audio.get("performer") or "").strip()[:300] or None
    file_name = str(audio.get("file_name") or "").strip()[:500] or None
    mime_type = str(audio.get("mime_type") or "").strip()[:120] or None
    unique_id = str(audio.get("file_unique_id") or "").strip()[:200] or None
    try:
        duration = int(audio.get("duration")) if audio.get("duration") is not None else None
    except (TypeError, ValueError, OverflowError):
        duration = None

    source_label, source_url = _source_details(message, chat)
    try:
        message_date = int(message.get("date") or 0)
    except (TypeError, ValueError, OverflowError):
        message_date = 0
    created_at = (
        datetime.fromtimestamp(message_date, timezone.utc).isoformat(timespec="seconds")
        if message_date > 0 else datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    cursor = conn.execute(
        """INSERT OR IGNORE INTO discovery_feed_tracks
           (chat_id, message_id, telegram_file_id, telegram_file_unique_id,
            title, artist, duration_seconds, mime_type, file_name, file_size_bytes,
            source_label, source_url, created_at, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'public')""",
        (
            chat_id, message_id, file_id, unique_id, title, artist, duration,
            mime_type, file_name, file_size or None, source_label, source_url, created_at,
        ),
    )
    return int(cursor.lastrowid) if cursor.rowcount == 1 else None


def _is_direct_audio_url(value: Any, mime_type: Any) -> bool:
    url = str(value or "").strip()
    if not url.startswith("https://"):
        return False
    if str(mime_type or "").casefold().startswith("audio/"):
        return True
    try:
        return PurePosixPath(urlparse(url).path).suffix.casefold() in AUDIO_EXTENSIONS
    except ValueError:
        return False


def list_discovery_feed(conn, limit: int = 30) -> List[Dict[str, Any]]:
    """Return public archive posts plus public FX catalog tracks with shareable audio."""
    ensure_discovery_feed_schema(conn)
    page_size = max(1, min(int(limit), 60))
    items: List[Dict[str, Any]] = []

    archive_rows = conn.execute(
        """SELECT id, title, artist, duration_seconds, mime_type, source_label,
                  source_url, created_at
             FROM discovery_feed_tracks
            WHERE status='public'
            ORDER BY created_at DESC, id DESC
            LIMIT ?""",
        (page_size,),
    ).fetchall()
    for row in archive_rows:
        item = dict(row)
        item.update({
            "type": "fx_discovery",
            "source_kind": "archive",
            "cover_url": None,
        })
        items.append(item)

    catalog_rows = conn.execute(
        """SELECT t.public_id, t.title, t.version_label, t.duration_ms,
                  COALESCE((
                    SELECT group_concat(name, ', ') FROM (
                        SELECT a.name AS name
                          FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                         WHERE ta.track_id=t.id
                         ORDER BY CASE WHEN ta.role='primary' THEN 0 ELSE 1 END,
                                  ta.position, a.name COLLATE NOCASE
                    )
                  ), '') AS artist,
                  (
                    SELECT aa.source_url
                      FROM track_artworks ta JOIN artwork_assets aa ON aa.id=ta.artwork_id
                     WHERE ta.track_id=t.id
                       AND aa.rights_status IN ('licensed','public_domain')
                       AND aa.source_url LIKE 'https://%'
                     ORDER BY ta.is_primary DESC, ta.position, ta.artwork_id DESC
                     LIMIT 1
                  ) AS cover_url,
                  s.id AS source_id, s.telegram_file_id, s.source_url,
                  s.mime_type, s.provider, s.created_at
             FROM tracks t
             JOIN audio_sources s ON s.id=(
                    SELECT s2.id
                      FROM audio_sources s2
                     WHERE s2.track_id=t.id
                       AND s2.availability_status IN ('available','unknown')
                       AND s2.rights_status IN ('licensed','public_domain','user_supplied')
                       AND COALESCE(s2.provider,'') NOT IN ('FX Personal Media','fx_legacy_tg_media')
                       AND (
                            (s2.source_type='telegram' AND COALESCE(s2.telegram_file_id,'')<>'')
                            OR (s2.source_url LIKE 'https://%')
                       )
                     ORDER BY CASE s2.availability_status WHEN 'available' THEN 0 ELSE 1 END,
                              s2.id
                     LIMIT 1
             )
            WHERE t.visibility_status='public'
              AND t.verification_status='verified'
            ORDER BY COALESCE(s.created_at,t.created_at) DESC, t.id DESC
            LIMIT ?""",
        (page_size,),
    ).fetchall()
    for row in catalog_rows:
        item = dict(row)
        if item.get("source_url") and not _is_direct_audio_url(item["source_url"], item.get("mime_type")):
            item["source_url"] = None
        if not item.get("source_url") and not item.get("telegram_file_id"):
            continue
        item["type"] = "fx_discovery"
        item["source_kind"] = "catalog"
        item["id"] = "catalog:" + str(item.pop("public_id"))
        item["duration_seconds"] = (
            max(0, int(item["duration_ms"])) // 1000 if item.get("duration_ms") is not None else None
        )
        item["source_label"] = "FX Collection"
        items.append(item)

    items.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return items[:page_size]


def list_archive_discovery_tracks(conn, limit: int = 30) -> List[Dict[str, Any]]:
    """Return only entries intentionally published from the configured archive channel."""
    ensure_discovery_feed_schema(conn)
    page_size = max(1, min(int(limit), 500))
    rows = conn.execute(
        """SELECT id, title, artist, duration_seconds, source_label, source_url, created_at
             FROM discovery_feed_tracks
            WHERE status='public'
            ORDER BY created_at DESC, id DESC
            LIMIT ?""",
        (page_size,),
    ).fetchall()
    return [
        {
            "public_id": "archive:" + str(row["id"]),
            "archive_id": int(row["id"]),
            "title": row["title"],
            "artist_names": row["artist"] or "",
            "primary_artist_name": row["artist"] or "",
            "duration_ms": int(row["duration_seconds"]) * 1000 if row["duration_seconds"] else None,
            "artwork_url": None,
            "primary_artist_public_id": None,
            "release_public_id": None,
            "release_title": row["source_label"] or "Telegram",
            "source_label": row["source_label"] or "Telegram",
            "source_url": row["source_url"],
            "created_at": row["created_at"],
            "source_kind": "archive",
        }
        for row in rows
    ]

def get_archive_discovery_track(conn, track_id: int):
    ensure_discovery_feed_schema(conn)
    return conn.execute(
        """SELECT telegram_file_id, mime_type
             FROM discovery_feed_tracks
            WHERE id=? AND status='public'""",
        (int(track_id),),
    ).fetchone()


def get_public_catalog_discovery_source(conn, source_id: int):
    return conn.execute(
        """SELECT s.telegram_file_id, s.mime_type
             FROM audio_sources s
             JOIN tracks t ON t.id=s.track_id
            WHERE s.id=? AND s.source_type='telegram'
              AND COALESCE(s.telegram_file_id,'')<>''
              AND s.availability_status IN ('available','unknown')
              AND s.rights_status IN ('licensed','public_domain','user_supplied')
              AND COALESCE(s.provider,'') NOT IN ('FX Personal Media','fx_legacy_tg_media')
              AND t.visibility_status='public'
              AND t.verification_status='verified'""",
        (int(source_id),),
    ).fetchone()
