"""Queued, conservative indexing of Telegram audio metadata into the shared FX catalog.

The queue stores legacy media row references only. Telegram file IDs and the
audio bytes never enter catalog.db or public catalog responses.
"""
from __future__ import annotations

import re
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

from backend.catalog_intake import normalize_catalog_match_text
from backend.media_artwork import extract_audio_metadata


MAX_TELEGRAM_BOT_FILE_BYTES = 20 * 1024 * 1024
MAX_INDEX_ATTEMPTS = 5
JOB_LEASE_MINUTES = 10
UNKNOWN_ARTISTS = {
    "", "telegram", "видео тг", "видео telegram", "unknown", "unknown artist",
    "неизвестен", "неизвестно", "без исполнителя", "none", "null", "-",
}
AUDIO_SOURCE_PROVIDER = "FX Personal Media"
AUDIO_SOURCE_PREFIX = "fx-tg-media:"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: Optional[datetime] = None) -> str:
    return (value or _now()).isoformat(timespec="seconds")


def enqueue_media_for_indexing(
    catalog_conn: sqlite3.Connection,
    media_id: int,
    owner_user_id: str,
) -> bool:
    """Queue one newly received personal audio row; idempotent by media ID."""
    media_id = int(media_id)
    owner = str(owner_user_id or "").strip()
    if media_id <= 0 or not owner:
        return False
    cursor = catalog_conn.execute(
        """INSERT OR IGNORE INTO catalog_index_jobs
           (media_id, owner_user_id, status, next_attempt_at, created_at, updated_at)
           VALUES (?, ?, 'pending', ?, ?, ?)""",
        (media_id, owner, _stamp(), _stamp(), _stamp()),
    )
    return cursor.rowcount == 1


def enqueue_unindexed_media(
    catalog_conn: sqlite3.Connection,
    legacy_conn: sqlite3.Connection,
    *,
    limit: int = 250,
) -> int:
    """Backfill old Telegram audio rows without re-queuing finished or queued IDs."""
    try:
        cap = max(1, min(int(limit), 2000))
    except (TypeError, ValueError, OverflowError):
        cap = 250

    indexed_ids = set()
    for row in catalog_conn.execute(
        """SELECT external_source_id FROM audio_sources
           WHERE provider=? AND external_source_id LIKE ?""",
        (AUDIO_SOURCE_PROVIDER, AUDIO_SOURCE_PREFIX + "%"),
    ).fetchall():
        value = str(row["external_source_id"] or "")
        try:
            indexed_ids.add(int(value[len(AUDIO_SOURCE_PREFIX):]))
        except (ValueError, TypeError):
            continue

    queued_ids = {
        int(row["media_id"])
        for row in catalog_conn.execute(
            "SELECT media_id FROM catalog_index_jobs"
        ).fetchall()
    }

    queued = 0
    rows = legacy_conn.execute(
        """SELECT id, user_id FROM tg_media
           WHERE media_type='tg_audio'
           ORDER BY id"""
    )
    for row in rows:
        media_id = int(row["id"])
        if media_id in indexed_ids or media_id in queued_ids:
            continue
        if enqueue_media_for_indexing(catalog_conn, media_id, str(row["user_id"] or "")):
            queued += 1
            if queued >= cap:
                break
    if queued:
        catalog_conn.commit()
    return queued


def _claim_job(catalog_conn: sqlite3.Connection):
    # Queue inserts may have been performed by the caller in the current
    # transaction. Commit them before acquiring the short claim lock.
    if catalog_conn.in_transaction:
        catalog_conn.commit()
    now = _now()
    now_text = _stamp(now)
    lease_text = _stamp(now + timedelta(minutes=JOB_LEASE_MINUTES))
    catalog_conn.execute("BEGIN IMMEDIATE")
    row = catalog_conn.execute(
        """SELECT id, media_id, owner_user_id, attempts
           FROM catalog_index_jobs
           WHERE (status='pending' AND next_attempt_at<=?)
              OR (status='processing' AND lease_until IS NOT NULL AND lease_until<=?)
           ORDER BY id
           LIMIT 1""",
        (now_text, now_text),
    ).fetchone()
    if not row:
        catalog_conn.commit()
        return None
    catalog_conn.execute(
        """UPDATE catalog_index_jobs
           SET status='processing', attempts=attempts+1, lease_until=?,
               updated_at=?, last_error=NULL
           WHERE id=?""",
        (lease_text, now_text, int(row["id"])),
    )
    catalog_conn.commit()
    return {
        "id": int(row["id"]),
        "media_id": int(row["media_id"]),
        "owner_user_id": str(row["owner_user_id"]),
        "attempts": int(row["attempts"]) + 1,
    }


def _finish_job(catalog_conn, job_id: int, status: str, reason: Optional[str] = None):
    catalog_conn.execute(
        """UPDATE catalog_index_jobs
           SET status=?, lease_until=NULL, last_error=?, updated_at=?
           WHERE id=?""",
        (status, str(reason or "")[:240] or None, _stamp(), int(job_id)),
    )
    catalog_conn.commit()


def _retry_job(catalog_conn, job: dict, reason: str):
    attempts = int(job["attempts"])
    if attempts >= MAX_INDEX_ATTEMPTS:
        _finish_job(catalog_conn, job["id"], "failed", reason)
        return "failed"
    delay = min(60 * (2 ** max(0, attempts - 1)), 3600)
    retry_at = _stamp(_now() + timedelta(seconds=delay))
    catalog_conn.execute(
        """UPDATE catalog_index_jobs
           SET status='pending', next_attempt_at=?, lease_until=NULL,
               last_error=?, updated_at=?
           WHERE id=?""",
        (retry_at, str(reason or "download_failed")[:240], _stamp(), int(job["id"])),
    )
    catalog_conn.commit()
    return "retry"


def _clean_text(value, *, max_length: int = 500) -> str:
    return " ".join(str(value or "").replace("\x00", " ").split()).strip()[:max_length]


def _usable_artist(value) -> str:
    name = _clean_text(value, max_length=200)
    if normalize_catalog_match_text(name) in {
        normalize_catalog_match_text(item) for item in UNKNOWN_ARTISTS
    }:
        return ""
    return name


def _release_date_precision(value: str) -> str:
    text = str(value or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", text):
        return "day"
    if re.match(r"^\d{4}-\d{2}", text):
        return "month"
    if re.match(r"^\d{4}$", text):
        return "year"
    return "unknown"


def _get_or_create_artist(conn, name: str) -> int:
    key = normalize_catalog_match_text(name)
    conn.create_function("fx_casefold", 1, lambda value: normalize_catalog_match_text(value))
    rows = conn.execute(
        """SELECT id FROM artists WHERE fx_casefold(name)=?
           ORDER BY id LIMIT 2""",
        (key,),
    ).fetchall()
    if not rows:
        rows = conn.execute(
            """SELECT DISTINCT a.id
               FROM artists a JOIN artist_aliases aa ON aa.artist_id=a.id
               WHERE fx_casefold(aa.alias)=?
               ORDER BY a.id LIMIT 2""",
            (key,),
        ).fetchall()
    if rows:
        # Exact normalized artist/alias match; prefer the oldest canonical entry.
        return int(rows[0]["id"])

    cursor = conn.execute(
        """INSERT INTO artists
           (public_id, name, artist_type, description, notes,
            verification_status, visibility_status, metadata_origin)
           VALUES (?, ?, 'unknown', NULL,
                   'Автоматически создано из тегов аудиофайлов.',
                   'needs_review', 'public', 'audio_tags')""",
        (str(uuid.uuid4()), name),
    )
    return int(cursor.lastrowid)


def _get_or_create_track(conn, metadata: dict, title: str, artist_id: int) -> int:
    isrc = _clean_text(metadata.get("isrc"), max_length=20) or None
    if isrc:
        row = conn.execute(
            "SELECT id FROM tracks WHERE isrc=? ORDER BY id LIMIT 1",
            (isrc,),
        ).fetchone()
        if row:
            return int(row["id"])

    duration = metadata.get("duration_ms")
    try:
        duration = int(duration) if duration is not None else None
    except (TypeError, ValueError, OverflowError):
        duration = None

    conn.create_function("fx_casefold", 1, lambda value: normalize_catalog_match_text(value))
    candidates = conn.execute(
        """SELECT t.id, t.duration_ms
           FROM tracks t
           JOIN track_artists ta ON ta.track_id=t.id AND ta.artist_id=?
           WHERE fx_casefold(t.title)=?
           ORDER BY t.id
           LIMIT 20""",
        (artist_id, normalize_catalog_match_text(title)),
    ).fetchall()
    for candidate in candidates:
        existing_duration = candidate["duration_ms"]
        if duration is None or existing_duration is None or abs(int(existing_duration) - duration) <= 3000:
            return int(candidate["id"])

    cursor = conn.execute(
        """INSERT INTO tracks
           (public_id, title, version_type, duration_ms, isrc, notes,
            verification_status, visibility_status, metadata_origin)
           VALUES (?, ?, 'original', ?, ?, ?,
                   'needs_review', 'public', 'audio_tags')""",
        (
            str(uuid.uuid4()), title, duration, isrc,
            "Автоматически создано из тегов аудиофайла; может потребоваться уточнение.",
        ),
    )
    track_id = int(cursor.lastrowid)
    conn.execute(
        "INSERT OR IGNORE INTO track_artists(track_id,artist_id,role,position) VALUES (?,?,'primary',0)",
        (track_id, artist_id),
    )
    return track_id


def _get_or_create_release(conn, title: str, artist_id: int, metadata: dict) -> int:
    key = normalize_catalog_match_text(title)
    conn.create_function("fx_casefold", 1, lambda value: normalize_catalog_match_text(value))
    row = conn.execute(
        """SELECT r.id FROM releases r
           JOIN release_artists ra ON ra.release_id=r.id AND ra.artist_id=?
           WHERE fx_casefold(r.title)=?
           ORDER BY r.id LIMIT 1""",
        (artist_id, key),
    ).fetchone()
    if row:
        return int(row["id"])

    date_value = _clean_text(metadata.get("date"), max_length=40) or None
    precision = _release_date_precision(date_value or "")
    track_total = metadata.get("track_total")
    release_type = "single" if track_total == 1 else "album"
    cursor = conn.execute(
        """INSERT INTO releases
           (public_id,title,release_type,release_date,date_precision,label,notes,
            verification_status,visibility_status,metadata_origin)
           VALUES (?,?,?,?,?,?,?,'needs_review','public','audio_tags')""",
        (
            str(uuid.uuid4()), title, release_type, date_value, precision,
            _clean_text(metadata.get("label"), max_length=200) or None,
            "Автоматически создано из тегов аудиофайлов; может потребоваться уточнение.",
        ),
    )
    release_id = int(cursor.lastrowid)
    conn.execute(
        "INSERT OR IGNORE INTO release_artists(release_id,artist_id,role,position) VALUES (?,?,'primary',0)",
        (release_id, artist_id),
    )
    return release_id


def _attach_track_to_release(conn, release_id: int, track_id: int, metadata: dict):
    existing = conn.execute(
        """SELECT 1 FROM release_tracks WHERE release_id=? AND track_id=? LIMIT 1""",
        (release_id, track_id),
    ).fetchone()
    if existing:
        return

    try:
        disc = int(metadata.get("disc_number") or 1)
    except (TypeError, ValueError, OverflowError):
        disc = 1
    disc = max(1, disc)
    try:
        number = int(metadata.get("track_number") or 0)
    except (TypeError, ValueError, OverflowError):
        number = 0
    if number <= 0:
        row = conn.execute(
            "SELECT COALESCE(MAX(track_number),0)+1 AS next_number FROM release_tracks WHERE release_id=? AND disc_number=?",
            (release_id, disc),
        ).fetchone()
        number = int(row["next_number"])
    occupied = conn.execute(
        "SELECT track_id FROM release_tracks WHERE release_id=? AND disc_number=? AND track_number=?",
        (release_id, disc, number),
    ).fetchone()
    if occupied and int(occupied["track_id"]) != int(track_id):
        row = conn.execute(
            "SELECT COALESCE(MAX(track_number),0)+1 AS next_number FROM release_tracks WHERE release_id=? AND disc_number=?",
            (release_id, disc),
        ).fetchone()
        number = int(row["next_number"])
    conn.execute(
        """INSERT OR IGNORE INTO release_tracks
           (release_id,track_id,disc_number,track_number)
           VALUES (?,?,?,?)""",
        (release_id, track_id, disc, number),
    )


def _attach_genres(conn, track_id: int, genres):
    for index, value in enumerate(genres or []):
        name = _clean_text(value, max_length=100)
        if not name:
            continue
        slug = normalize_catalog_match_text(name).replace(" ", "-")[:120]
        if not slug:
            continue
        conn.execute(
            "INSERT OR IGNORE INTO genres(name,slug) VALUES (?,?)",
            (name, slug),
        )
        genre = conn.execute("SELECT id FROM genres WHERE slug=?", (slug,)).fetchone()
        if not genre:
            continue
        conn.execute(
            """INSERT OR IGNORE INTO track_genres
               (track_id,genre_id,is_primary,confidence,source_note)
               VALUES (?,?,?,0.95,'embedded audio tag')""",
            (track_id, int(genre["id"]), 1 if index == 0 else 0),
        )


def _attach_audio_source(conn, media_id: int, track_id: int, row, metadata: dict):
    external_id = AUDIO_SOURCE_PREFIX + str(int(media_id))
    existing = conn.execute(
        """SELECT id FROM audio_sources
           WHERE provider=? AND external_source_id=? LIMIT 1""",
        (AUDIO_SOURCE_PROVIDER, external_id),
    ).fetchone()
    values = (
        track_id,
        _clean_text(row["mime_type"], max_length=100) or None,
        int(row["file_size_bytes"]) if row["file_size_bytes"] not in (None, "") else None,
        metadata.get("bitrate_kbps"),
        metadata.get("sample_rate_hz"),
        metadata.get("duration_ms"),
        _stamp(),
    )
    if existing:
        conn.execute(
            """UPDATE audio_sources SET track_id=?, mime_type=?, file_size_bytes=?,
                      bitrate_kbps=?, sample_rate_hz=?, duration_ms=?,
                      availability_status='available', rights_status='personal',
                      updated_at=? WHERE id=?""",
            (*values, int(existing["id"])),
        )
        return

    conn.execute(
        """INSERT INTO audio_sources
           (public_id,track_id,source_type,provider,external_source_id,mime_type,
            file_size_bytes,bitrate_kbps,sample_rate_hz,duration_ms,
            availability_status,rights_status,created_at,updated_at)
           VALUES (?,?,'telegram',?,?,?,?,?,?,?,'available','personal',?,?)""",
        (
            str(uuid.uuid4()), track_id, AUDIO_SOURCE_PROVIDER, external_id,
            values[1], values[2], values[3], values[4], values[5], values[6], values[6],
        ),
    )


def _index_metadata(catalog_conn, media_row, metadata: Optional[dict]) -> Optional[Dict[str, int]]:
    data = metadata or {}
    title = _clean_text(data.get("title") or media_row["title"], max_length=300)
    title = re.sub(r"\.(mp3|m4a|ogg|oga|wav|flac|aac)$", "", title, flags=re.IGNORECASE).strip()
    artist = _usable_artist(
        data.get("primary_artist") or data.get("album_artist") or data.get("artist") or media_row["artist"]
    )
    if not title or not artist or normalize_catalog_match_text(title) in {
        "audio", "telegram audio", "аудио", "аудио из telegram", "без названия"
    }:
        return None

    artist_id = _get_or_create_artist(catalog_conn, artist)
    track_id = _get_or_create_track(catalog_conn, data, title, artist_id)
    _attach_genres(catalog_conn, track_id, data.get("genres") or [])

    album = _clean_text(data.get("album"), max_length=300)
    release_id = None
    if album:
        release_id = _get_or_create_release(catalog_conn, album, artist_id, data)
        _attach_track_to_release(catalog_conn, release_id, track_id, data)

    _attach_audio_source(catalog_conn, int(media_row["id"]), track_id, media_row, data)
    return {
        "artist_id": artist_id,
        "track_id": track_id,
        "release_id": release_id,
    }


def process_index_batch(
    catalog_conn: sqlite3.Connection,
    legacy_conn: sqlite3.Connection,
    downloader: Callable[[int, str], Optional[bytes]],
    *,
    limit: int = 3,
) -> Dict[str, int]:
    """Process a small batch. Downloads and tag parsing happen outside DB write locks."""
    try:
        cap = max(1, min(int(limit), 20))
    except (TypeError, ValueError, OverflowError):
        cap = 3

    stats = {"processed": 0, "done": 0, "skipped": 0, "retry": 0, "failed": 0}
    for _ in range(cap):
        job = _claim_job(catalog_conn)
        if not job:
            break
        stats["processed"] += 1
        media_row = legacy_conn.execute(
            """SELECT id,user_id,media_type,title,artist,file_id,file_path,
                      file_name,mime_type,file_size_bytes,duration_seconds
               FROM tg_media WHERE id=? AND user_id=? LIMIT 1""",
            (job["media_id"], job["owner_user_id"]),
        ).fetchone()
        if not media_row or media_row["media_type"] != "tg_audio":
            _finish_job(catalog_conn, job["id"], "skipped", "media_row_missing_or_not_audio")
            stats["skipped"] += 1
            continue

        size = media_row["file_size_bytes"]
        try:
            size = int(size) if size not in (None, "") else None
        except (TypeError, ValueError, OverflowError):
            size = None
        if size is not None and size > MAX_TELEGRAM_BOT_FILE_BYTES:
            _finish_job(catalog_conn, job["id"], "skipped", "telegram_bot_api_file_limit_20mb")
            stats["skipped"] += 1
            continue

        try:
            audio_bytes = downloader(job["media_id"], job["owner_user_id"])
        except Exception as exc:
            result = _retry_job(catalog_conn, job, "download_error:" + type(exc).__name__)
            stats[result] += 1
            continue
        if not audio_bytes:
            result = _retry_job(catalog_conn, job, "download_unavailable_or_proxy_error")
            stats[result] += 1
            continue
        if len(audio_bytes) > MAX_TELEGRAM_BOT_FILE_BYTES:
            _finish_job(catalog_conn, job["id"], "skipped", "telegram_bot_api_file_limit_20mb")
            stats["skipped"] += 1
            continue

        try:
            metadata = extract_audio_metadata(audio_bytes)
            with catalog_conn:
                result = _index_metadata(catalog_conn, media_row, metadata)
            if result is None:
                _finish_job(catalog_conn, job["id"], "skipped", "missing_title_or_artist_tags")
                stats["skipped"] += 1
            else:
                _finish_job(catalog_conn, job["id"], "done")
                stats["done"] += 1
        except (sqlite3.Error, ValueError, TypeError) as exc:
            detail = _clean_text(exc, max_length=150)
            result = _retry_job(catalog_conn, job, "catalog_error:{}:{}".format(type(exc).__name__, detail))
            stats[result] += 1
        except Exception as exc:
            detail = _clean_text(exc, max_length=150)
            result = _retry_job(catalog_conn, job, "index_error:{}:{}".format(type(exc).__name__, detail))
            stats[result] += 1

    return stats


def get_indexer_status(catalog_conn) -> Dict[str, int]:
    result = {"pending": 0, "processing": 0, "done": 0, "skipped": 0, "failed": 0, "total": 0}
    rows = catalog_conn.execute(
        "SELECT status, COUNT(*) AS count FROM catalog_index_jobs GROUP BY status"
    ).fetchall()
    for row in rows:
        result[str(row["status"])] = int(row["count"])
    result["total"] = sum(result[key] for key in ("pending", "processing", "done", "skipped", "failed"))
    return result
