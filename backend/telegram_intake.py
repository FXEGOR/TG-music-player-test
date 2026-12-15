"""Helpers for identifying duplicate Telegram uploads without mixing user libraries."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Optional


_GENERIC_ARTISTS = {"", "telegram", "unknown", "unknown artist", "исполнитель не указан"}


def normalize_media_label(value: Any) -> str:
    """Normalize a tagged title/artist for conservative duplicate matching."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    text = re.sub(r"\.(mp3|m4a|ogg|oga|wav|flac|aac|mp4|webm|mov|m4v)$", "", text)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def resolve_media_duration(
    stored_duration_seconds: Any,
    catalog_duration_ms: Any = None,
) -> Optional[float]:
    """Prefer canonical catalog duration; otherwise reuse Telegram's stored duration.

    Returning the Telegram duration avoids opening extra audio streams just to
    discover metadata that was already included in the incoming Bot API update.
    """
    if catalog_duration_ms is not None:
        try:
            return max(0, int(catalog_duration_ms)) / 1000
        except (TypeError, ValueError, OverflowError):
            pass

    try:
        stored_seconds = int(stored_duration_seconds)
    except (TypeError, ValueError, OverflowError):
        return None
    return stored_seconds if stored_seconds > 0 else None


def _positive_int(value: Any) -> Optional[int]:
    try:
        parsed = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if parsed > 0 else None


def _row_value(row: Any, key: str) -> Any:
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return None


def find_user_media_duplicate(
    conn,
    *,
    user_id: str,
    media_type: str,
    file_unique_id: Optional[str],
    file_id: Optional[str],
    title: str,
    artist: str,
    duration_seconds: Optional[int],
    file_size_bytes: Optional[int],
) -> Optional[dict]:
    """Find an exact or probable duplicate inside one owner's own media library.

    Telegram file_unique_id is the strongest signal. file_id is the exact fallback.
    When neither is shared (for example, a file was re-encoded), matching title,
    artist, duration and size is treated as an exact metadata duplicate. Matching
    only title/artist/duration is a warning, not a block, so versions are retained.
    """
    rows = conn.execute(
        """SELECT id, title, artist, file_id, file_unique_id,
                  duration_seconds, file_size_bytes
           FROM tg_media
           WHERE user_id=? AND media_type=?
           ORDER BY id DESC""",
        (str(user_id), str(media_type)),
    ).fetchall()

    incoming_unique = str(file_unique_id or "").strip()
    incoming_file = str(file_id or "").strip()
    incoming_title = normalize_media_label(title)
    incoming_artist = normalize_media_label(artist)
    incoming_duration = _positive_int(duration_seconds)
    incoming_size = _positive_int(file_size_bytes)
    possible = None

    for row in rows:
        existing_unique = str(_row_value(row, "file_unique_id") or "").strip()
        existing_file = str(_row_value(row, "file_id") or "").strip()
        existing_title = normalize_media_label(_row_value(row, "title"))
        existing_artist = normalize_media_label(_row_value(row, "artist"))
        existing_duration = _positive_int(_row_value(row, "duration_seconds"))
        existing_size = _positive_int(_row_value(row, "file_size_bytes"))

        if incoming_unique and existing_unique and incoming_unique == existing_unique:
            return {
                "media_id": int(_row_value(row, "id")),
                "title": _row_value(row, "title") or "",
                "artist": _row_value(row, "artist") or "",
                "match_type": "exact",
                "reason": "file_unique_id",
            }
        if incoming_file and existing_file and incoming_file == existing_file:
            return {
                "media_id": int(_row_value(row, "id")),
                "title": _row_value(row, "title") or "",
                "artist": _row_value(row, "artist") or "",
                "match_type": "exact",
                "reason": "file_id",
            }

        if (
            not incoming_title
            or incoming_title != existing_title
            or not incoming_duration
            or incoming_duration != existing_duration
        ):
            continue

        incoming_artist_generic = incoming_artist in _GENERIC_ARTISTS
        existing_artist_generic = existing_artist in _GENERIC_ARTISTS
        same_artist = (
            incoming_artist == existing_artist
            if not (incoming_artist_generic or existing_artist_generic)
            else incoming_artist_generic and existing_artist_generic
        )
        if not same_artist:
            continue

        result = {
            "media_id": int(_row_value(row, "id")),
            "title": _row_value(row, "title") or "",
            "artist": _row_value(row, "artist") or "",
            "match_type": "possible",
            "reason": "title_artist_duration",
        }
        if incoming_size and existing_size and incoming_size == existing_size:
            result["match_type"] = "exact"
            result["reason"] = "title_artist_duration_size"
            return result
        if possible is None:
            possible = result

    return possible


def telegram_reply_targets(*, chat_type: str, chat_id: Any, sender_id: Any = None):
    """Return (primary, fallback): DM an uploader from a group, then fall back to group."""
    kind = str(chat_type or "").casefold()
    if kind == "private":
        return (chat_id, None) if chat_id is not None else (None, None)
    if kind in {"group", "supergroup"} and sender_id is not None:
        return sender_id, chat_id
    # Channel posts have no individual recipient and should not receive a bot reply.
    return None, None
