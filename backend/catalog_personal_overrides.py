"""Owner-scoped display-name overrides for personal Telegram audio rows."""
from __future__ import annotations

import sqlite3
from typing import Dict, Iterable, Optional


def normalize_override_text(value, *, field: str, max_length: int) -> Optional[str]:
    """Normalize a user-visible override; an empty value clears that field."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("{} must be text".format(field))
    text = " ".join(value.replace("\x00", " ").split()).strip()
    if len(text) > max_length:
        raise ValueError("{} is too long (maximum {} characters)".format(field, max_length))
    return text or None


def save_personal_media_override(
    conn: sqlite3.Connection,
    *,
    owner_user_id: str,
    media_id: int,
    title_override: Optional[str],
    artist_override: Optional[str],
) -> bool:
    """Upsert one user's display overrides; return whether an override remains."""
    owner = str(owner_user_id or "").strip()
    media_id = int(media_id)
    if not owner or media_id <= 0:
        raise ValueError("Invalid owner or media ID")

    title_override = normalize_override_text(
        title_override, field="title", max_length=300
    )
    artist_override = normalize_override_text(
        artist_override, field="artist", max_length=200
    )

    if title_override is None and artist_override is None:
        conn.execute(
            "DELETE FROM personal_media_metadata_overrides WHERE media_id=? AND owner_user_id=?",
            (media_id, owner),
        )
        conn.commit()
        return False

    conn.execute(
        """INSERT INTO personal_media_metadata_overrides
           (media_id, owner_user_id, title_override, artist_override, updated_at)
           VALUES (?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))
           ON CONFLICT(media_id) DO UPDATE SET
               owner_user_id=excluded.owner_user_id,
               title_override=excluded.title_override,
               artist_override=excluded.artist_override,
               updated_at=excluded.updated_at""",
        (media_id, owner, title_override, artist_override),
    )
    conn.commit()
    return True


def load_personal_media_overrides(
    conn: sqlite3.Connection,
    *,
    owner_user_id: str,
    media_ids: Iterable[int],
) -> Dict[int, Dict[str, Optional[str]]]:
    """Load overrides only for one authenticated owner and a bounded media set."""
    owner = str(owner_user_id or "").strip()
    ids = []
    seen = set()
    for value in media_ids:
        try:
            media_id = int(value)
        except (TypeError, ValueError, OverflowError):
            continue
        if media_id > 0 and media_id not in seen:
            seen.add(media_id)
            ids.append(media_id)
        if len(ids) >= 5000:
            break

    if not owner or not ids:
        return {}

    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        """SELECT media_id, title_override, artist_override
             FROM personal_media_metadata_overrides
            WHERE owner_user_id=? AND media_id IN ({})""".format(placeholders),
        [owner, *ids],
    ).fetchall()
    return {
        int(row["media_id"]): {
            "title_override": row["title_override"],
            "artist_override": row["artist_override"],
        }
        for row in rows
    }
