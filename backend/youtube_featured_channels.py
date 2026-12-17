"""Curated public YouTube channels for long-form music mixes.

Only curator-written fields and channel IDs are stored here. Metadata returned
by the YouTube Data API stays in the existing short-lived public cache.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")


def normalize_channel_id(value: Any) -> Optional[str]:
    channel_id = str(value or "").strip()
    return channel_id if _CHANNEL_ID_RE.fullmatch(channel_id) else None


def _clean_text(value: Any, limit: int) -> str:
    return str(value or "").replace("\x00", "").strip()[:limit]


def list_featured_channels(conn, *, include_hidden: bool = False) -> List[Dict[str, Any]]:
    where = "" if include_hidden else "WHERE visibility_status='public'"
    rows = conn.execute(
        """SELECT channel_id, custom_title, editorial_description,
                  display_order, visibility_status, created_at, updated_at
             FROM youtube_featured_channels
             """ + where + """
            ORDER BY display_order, id"""
    ).fetchall()
    return [dict(row) for row in rows]


def get_featured_channel(conn, channel_id: str, *, include_hidden: bool = False) -> Optional[Dict[str, Any]]:
    normalized = normalize_channel_id(channel_id)
    if not normalized:
        return None
    where = "" if include_hidden else " AND visibility_status='public'"
    row = conn.execute(
        """SELECT channel_id, custom_title, editorial_description,
                  display_order, visibility_status, created_at, updated_at
             FROM youtube_featured_channels
            WHERE channel_id=?""" + where,
        (normalized,),
    ).fetchone()
    return dict(row) if row else None


def create_featured_channel(
    conn, *, channel_id: str, custom_title: str = "",
    editorial_description: str = "", display_order: int = 0, now: str
) -> Dict[str, Any]:
    normalized = normalize_channel_id(channel_id)
    if not normalized:
        raise ValueError("Некорректный ID YouTube-канала")
    title = _clean_text(custom_title, 160)
    description = _clean_text(editorial_description, 2400)
    order = max(0, min(int(display_order), 100000))
    conn.execute(
        """INSERT INTO youtube_featured_channels
               (channel_id, custom_title, editorial_description,
                display_order, visibility_status, created_at, updated_at)
           VALUES (?, ?, ?, ?, 'public', ?, ?)""",
        (normalized, title, description, order, now, now),
    )
    return get_featured_channel(conn, normalized, include_hidden=True)


def update_featured_channel(
    conn, channel_id: str, *, custom_title: Optional[str] = None,
    editorial_description: Optional[str] = None,
    display_order: Optional[int] = None,
    visibility_status: Optional[str] = None, now: str
) -> Optional[Dict[str, Any]]:
    normalized = normalize_channel_id(channel_id)
    if not normalized:
        return None
    existing = get_featured_channel(conn, normalized, include_hidden=True)
    if not existing:
        return None

    values = {
        "custom_title": existing["custom_title"],
        "editorial_description": existing["editorial_description"],
        "display_order": int(existing["display_order"] or 0),
        "visibility_status": existing["visibility_status"],
    }
    if custom_title is not None:
        values["custom_title"] = _clean_text(custom_title, 160)
    if editorial_description is not None:
        values["editorial_description"] = _clean_text(editorial_description, 2400)
    if display_order is not None:
        values["display_order"] = max(0, min(int(display_order), 100000))
    if visibility_status is not None:
        status = str(visibility_status).strip().lower()
        if status not in {"public", "hidden"}:
            raise ValueError("Неизвестный статус публикации канала")
        values["visibility_status"] = status

    conn.execute(
        """UPDATE youtube_featured_channels
              SET custom_title=?, editorial_description=?, display_order=?,
                  visibility_status=?, updated_at=?
            WHERE channel_id=?""",
        (
            values["custom_title"], values["editorial_description"],
            values["display_order"], values["visibility_status"], now, normalized,
        ),
    )
    return get_featured_channel(conn, normalized, include_hidden=True)
