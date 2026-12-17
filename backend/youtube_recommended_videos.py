"""Curator-selected YouTube videos shown in the FX recommends section."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}


def normalize_video_id(value: Any) -> Optional[str]:
    video_id = str(value or "").strip()
    return video_id if _VIDEO_ID_RE.fullmatch(video_id) else None


def parse_youtube_video_reference(value: Any) -> Optional[str]:
    """Accept only a YouTube video ID or a supported HTTPS video URL."""
    raw = str(value or "").strip()
    direct = normalize_video_id(raw)
    if direct:
        return direct
    if not raw:
        return None
    candidate = raw if "://" in raw else "https://" + raw
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return None
    if parsed.scheme != "https" or (parsed.hostname or "").casefold() not in _ALLOWED_HOSTS:
        return None
    host = (parsed.hostname or "").casefold()
    if host in {"youtu.be", "www.youtu.be"}:
        parts = [part for part in parsed.path.split("/") if part]
        return normalize_video_id(parts[0]) if parts else None
    if parsed.path.rstrip("/") == "/watch":
        return normalize_video_id((parse_qs(parsed.query).get("v") or [""])[0])
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
        return normalize_video_id(parts[1])
    return None


def _clean_text(value: Any, limit: int) -> str:
    return str(value or "").replace("\x00", "").strip()[:limit]


def list_recommended_videos(conn, *, limit: int = 100) -> List[Dict[str, Any]]:
    safe_limit = max(1, min(int(limit), 100))
    rows = conn.execute(
        """SELECT video_id, channel_id, curator_note, display_order, created_at, updated_at
             FROM youtube_recommended_videos
            WHERE visibility_status='public'
            ORDER BY display_order, id
            LIMIT ?""",
        (safe_limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def create_recommended_video(
    conn, *, video_id: str, channel_id: str, curator_note: str = "",
    display_order: Optional[int] = None, now: str
) -> Dict[str, Any]:
    normalized_video = normalize_video_id(video_id)
    normalized_channel = str(channel_id or "").strip()
    if not normalized_video:
        raise ValueError("Некорректный ID YouTube-видео")
    if not _CHANNEL_ID_RE.fullmatch(normalized_channel):
        raise ValueError("Некорректный ID YouTube-канала")
    if display_order is None:
        row = conn.execute(
            "SELECT COALESCE(MAX(display_order), -1) + 1 AS next_order "
            "FROM youtube_recommended_videos"
        ).fetchone()
        order = int(row["next_order"] if row else 0)
    else:
        order = max(0, min(int(display_order), 100000))
    note = _clean_text(curator_note, 500)
    conn.execute(
        """INSERT INTO youtube_recommended_videos
               (video_id, channel_id, curator_note, display_order,
                visibility_status, created_at, updated_at)
           VALUES (?, ?, ?, ?, 'public', ?, ?)""",
        (normalized_video, normalized_channel, note, order, now, now),
    )
    row = conn.execute(
        """SELECT video_id, channel_id, curator_note, display_order, created_at, updated_at
             FROM youtube_recommended_videos WHERE video_id=?""",
        (normalized_video,),
    ).fetchone()
    return dict(row)


def delete_recommended_video(conn, video_id: str) -> bool:
    normalized = normalize_video_id(video_id)
    if not normalized:
        return False
    cursor = conn.execute(
        "DELETE FROM youtube_recommended_videos WHERE video_id=?",
        (normalized,),
    )
    return cursor.rowcount > 0
