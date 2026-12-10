"""Admin-safe search over Telegram intake rows and their canonical catalog metadata.

This module deliberately returns metadata only. It never exposes Telegram file IDs
or stream URLs; the Flask layer mints owner/admin-bound playback links separately.
"""
from __future__ import annotations

from typing import Any, Dict, List


MEDIA_COLUMNS = (
    "id", "user_id", "media_type", "title", "artist", "cover_url",
    "thumb_file_id", "thumb_file_path", "cover_source", "created_at",
    "file_unique_id", "file_name", "mime_type", "duration_seconds",
    "file_size_bytes", "source_chat_id", "source_chat_type",
    "source_chat_title", "source_message_id", "source_user_id",
    "source_username", "source_display_name",
)


def _catalog_media_id(provider: Any, external_source_id: Any) -> int | None:
    provider_name = str(provider or "")
    reference = str(external_source_id or "").strip()
    if provider_name == "FX Personal Media" and reference.startswith("fx-tg-media:"):
        reference = reference.split(":", 1)[1]
    elif provider_name != "fx_legacy_tg_media":
        return None
    if not reference.isdigit():
        return None
    media_id = int(reference)
    return media_id if media_id > 0 else None


def search_incoming_audio_rows(
    legacy_conn,
    catalog_conn,
    query: str,
    *,
    limit: int = 60,
) -> List[Dict[str, Any]]:
    """Find bot-received audio by intake or canonical catalog metadata.

    Results are keyed by the original tg_media row ID. A catalog-linked audio
    source augments that row with canonical title, artist, duration and artwork;
    it does not create a second media record or broaden personal-library access.
    Only personal Telegram catalog sources from the known intake providers are
    eligible for this search.
    """
    normalized_query = str(query or "").strip()[:120]
    if len(normalized_query) < 2:
        return []

    try:
        result_limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        result_limit = 60

    # SQLite's built-in NOCASE collation is ASCII-only. Register Python's
    # Unicode-aware casefold so Russian and other non-ASCII names search
    # consistently regardless of their capitalization.
    legacy_conn.create_function(
        "fx_casefold", 1, lambda value: str(value or "").casefold()
    )
    catalog_conn.create_function(
        "fx_casefold", 1, lambda value: str(value or "").casefold()
    )
    like = "%" + normalized_query.casefold() + "%"
    intake_where = """
        media_type='tg_audio' AND (
            fx_casefold(title) LIKE ?
            OR fx_casefold(artist) LIKE ?
            OR fx_casefold(user_id) LIKE ?
            OR fx_casefold(source_username) LIKE ?
            OR fx_casefold(source_display_name) LIKE ?
            OR fx_casefold(source_chat_title) LIKE ?
            OR fx_casefold(file_name) LIKE ?
            OR fx_casefold(source_chat_id) LIKE ?
            OR fx_casefold(source_message_id) LIKE ?
            OR fx_casefold(source_user_id) LIKE ?
        )
    """
    rows = legacy_conn.execute(
        "SELECT " + ", ".join(MEDIA_COLUMNS) +
        " FROM tg_media WHERE " + intake_where + " ORDER BY id DESC LIMIT ?",
        (like, like, like, like, like, like, like, like, like, like, result_limit),
    ).fetchall()

    by_id: Dict[int, Dict[str, Any]] = {
        int(row["id"]): dict(row) for row in rows
    }

    # Also search canonical metadata. This finds a received item even when its
    # original Telegram filename/title differs from the corrected catalog title.
    catalog_rows = catalog_conn.execute(
        """SELECT s.provider, s.external_source_id,
                  t.public_id, t.title, t.duration_ms,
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
            WHERE s.source_type='telegram'
              AND s.rights_status='personal'
              AND s.availability_status IN ('available','unknown')
              AND (
                    (s.provider='FX Personal Media'
                     AND s.external_source_id LIKE 'fx-tg-media:%')
                 OR (s.provider='fx_legacy_tg_media'
                     AND s.external_source_id GLOB '[0-9]*')
              )
              AND (
                    fx_casefold(t.title) LIKE ?
                    OR EXISTS (
                        SELECT 1
                          FROM track_artists ta
                          JOIN artists a ON a.id=ta.artist_id
                         WHERE ta.track_id=t.id
                           AND fx_casefold(a.name) LIKE ?
                    )
              )
            ORDER BY t.updated_at DESC, t.id DESC
            LIMIT ?""",
        (like, like, result_limit * 3),
    ).fetchall()

    catalog_by_media: Dict[int, Dict[str, Any]] = {}
    missing_ids = []
    for row in catalog_rows:
        media_id = _catalog_media_id(row["provider"], row["external_source_id"])
        if media_id is None:
            continue
        catalog_by_media.setdefault(media_id, {
            "public_id": row["public_id"],
            "title": row["title"] or "",
            "artist_names": row["artist_names"] or "",
            "duration_ms": row["duration_ms"],
            "artwork_url": row["artwork_url"] or "",
        })
        if media_id not in by_id and media_id not in missing_ids:
            missing_ids.append(media_id)

    for media_id in missing_ids[:result_limit]:
        row = legacy_conn.execute(
            "SELECT " + ", ".join(MEDIA_COLUMNS) +
            " FROM tg_media WHERE id=? AND media_type='tg_audio' LIMIT 1",
            (media_id,),
        ).fetchone()
        if row:
            by_id[media_id] = dict(row)

    result = []
    for media_id, row in by_id.items():
        row["catalog"] = catalog_by_media.get(media_id)
        result.append(row)

    result.sort(key=lambda item: int(item.get("id") or 0), reverse=True)
    return result[:result_limit]
