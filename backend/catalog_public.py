"""Read-only public search over explicitly published FX catalog cards.

This module deliberately returns catalog metadata only. Telegram file IDs,
personal media ownership, private notes and stream URLs are never selected.
"""
from __future__ import annotations

from typing import Any, Dict, List


def search_public_tracks(catalog_conn, query: str, *, limit: int = 40) -> List[Dict[str, Any]]:
    """Search public, editorially verified tracks by title, artist or release."""
    normalized = str(query or "").strip()[:120]
    if len(normalized) < 2:
        return []

    try:
        result_limit = max(1, min(int(limit), 60))
    except (TypeError, ValueError, OverflowError):
        result_limit = 40

    # SQLite's NOCASE collation is ASCII-only. Use Unicode casefold for Cyrillic
    # and other non-ASCII artist/track names.
    catalog_conn.create_function(
        "fx_casefold", 1, lambda value: str(value or "").casefold()
    )
    escaped = (
        normalized.casefold()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    like = "%" + escaped + "%"
    prefix = escaped + "%"

    rows = catalog_conn.execute(
        r"""
        SELECT
            t.public_id,
            t.title,
            t.version_label,
            t.version_type,
            t.duration_ms,
            t.metadata_origin,
            t.verification_status,
            (
                SELECT group_concat(artist_name, ', ')
                  FROM (
                    SELECT a.name AS artist_name
                      FROM track_artists ta
                      JOIN artists a ON a.id=ta.artist_id
                     WHERE ta.track_id=t.id
                     ORDER BY CASE WHEN ta.role='primary' THEN 0 ELSE 1 END,
                              ta.position, a.name COLLATE NOCASE
                  )
            ) AS artist_names,
            (
                SELECT a.name
                  FROM track_artists ta
                  JOIN artists a ON a.id=ta.artist_id
                 WHERE ta.track_id=t.id AND ta.role='primary'
                 ORDER BY ta.position, a.name COLLATE NOCASE
                 LIMIT 1
            ) AS primary_artist_name,
            (
                SELECT a.public_id
                  FROM track_artists ta
                  JOIN artists a ON a.id=ta.artist_id
                 WHERE ta.track_id=t.id AND ta.role='primary'
                   AND a.visibility_status='public'
                   AND (a.verification_status='verified' OR a.metadata_origin='audio_tags')
                 ORDER BY ta.position, a.name COLLATE NOCASE
                 LIMIT 1
            ) AS primary_artist_public_id,
            (
                SELECT r.title
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND (r.verification_status='verified' OR r.metadata_origin='audio_tags')
                 ORDER BY r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_title,
            (
                SELECT r.public_id
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND (r.verification_status='verified' OR r.metadata_origin='audio_tags')
                 ORDER BY r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_public_id,
            (
                SELECT aa.source_url
                  FROM track_artworks ta
                  JOIN artwork_assets aa ON aa.id=ta.artwork_id
                 WHERE ta.track_id=t.id
                   AND aa.rights_status IN ('licensed','public_domain')
                 ORDER BY ta.is_primary DESC, ta.position, ta.artwork_id DESC
                 LIMIT 1
            ) AS artwork_url
          FROM tracks t
         WHERE t.visibility_status='public'
           AND (t.verification_status='verified' OR t.metadata_origin='audio_tags')
           AND (
                fx_casefold(t.title) LIKE ? ESCAPE '\'
                OR EXISTS (
                    SELECT 1
                      FROM track_artists ta
                      JOIN artists a ON a.id=ta.artist_id
                     WHERE ta.track_id=t.id
                       AND fx_casefold(a.name) LIKE ? ESCAPE '\'
                )
                OR EXISTS (
                    SELECT 1
                      FROM release_tracks rt
                      JOIN releases r ON r.id=rt.release_id
                     WHERE rt.track_id=t.id
                       AND r.visibility_status='public'
                       AND (r.verification_status='verified' OR r.metadata_origin='audio_tags')
                       AND fx_casefold(r.title) LIKE ? ESCAPE '\'
                )
           )
         ORDER BY
           CASE WHEN fx_casefold(t.title) LIKE ? ESCAPE '\' THEN 0 ELSE 1 END,
           t.title COLLATE NOCASE,
           t.id
         LIMIT ?
        """,
        (like, like, like, prefix, result_limit),
    ).fetchall()

    return [dict(row) for row in rows]
