"""Safe operations for a user's Telegram media library."""
from __future__ import annotations

from typing import Iterable


def delete_personal_tg_media(conn, media_id: int, owner_user_ids: Iterable[str]) -> bool:
    """Delete one exact Telegram media row owned by the authenticated user.

    Matching by the row ID allows users to remove one duplicate without
    accidentally deleting other files with the same title and artist.
    """
    media_id = int(media_id)
    if media_id <= 0:
        return False

    owner_ids = sorted({str(value) for value in owner_user_ids if str(value)})
    if not owner_ids:
        return False

    placeholders = ",".join("?" for _ in owner_ids)
    cursor = conn.execute(
        f"DELETE FROM tg_media WHERE id=? AND user_id IN ({placeholders})",
        (media_id, *owner_ids),
    )
    return cursor.rowcount == 1

def hide_personal_tg_media(conn, media_id: int, owner_user_ids: Iterable[str]) -> bool:
    """Hide one exact Telegram media row from the library without removing its stream source."""
    media_id = int(media_id)
    if media_id <= 0:
        return False

    owner_ids = sorted({str(value) for value in owner_user_ids if str(value)})
    if not owner_ids:
        return False

    placeholders = ",".join("?" for _ in owner_ids)
    cursor = conn.execute(
        f"UPDATE tg_media SET library_hidden=1 WHERE id=? AND user_id IN ({placeholders})",
        (media_id, *owner_ids),
    )
    return cursor.rowcount == 1

