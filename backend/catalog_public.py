"""Read-only public search over explicitly published FX catalog cards.

This module deliberately returns catalog metadata only. Telegram file IDs,
personal media ownership, private notes and stream URLs are never selected.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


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
                   AND a.verification_status='verified'
                 ORDER BY ta.position, a.name COLLATE NOCASE
                 LIMIT 1
            ) AS primary_artist_public_id,
            (
                SELECT r.title
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
                 ORDER BY r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_title,
            (
                SELECT r.public_id
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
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
           AND t.verification_status='verified'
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
                       AND r.verification_status='verified'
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

def list_public_playable_tracks(catalog_conn, *, limit: int = 24) -> List[Dict[str, Any]]:
    """List recent published tracks that have a globally shareable audio source.

    Personal Telegram sources are deliberately excluded. Only an audio source
    explicitly marked licensed or public-domain and currently available can
    enter the shared listening feed.
    """
    try:
        result_limit = max(1, min(int(limit), 60))
    except (TypeError, ValueError, OverflowError):
        result_limit = 24

    rows = catalog_conn.execute(
        """
        SELECT
            t.public_id,
            t.title,
            t.version_label,
            t.version_type,
            t.duration_ms,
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
                   AND a.verification_status='verified'
                 ORDER BY ta.position, a.name COLLATE NOCASE
                 LIMIT 1
            ) AS primary_artist_public_id,
            (
                SELECT r.title
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
                 ORDER BY r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_title,
            (
                SELECT r.public_id
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
                 ORDER BY r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_public_id,
            (
                SELECT aa.source_url
                  FROM track_artworks ta
                  JOIN artwork_assets aa ON aa.id=ta.artwork_id
                 WHERE ta.track_id=t.id
                   AND aa.rights_status IN ('licensed','public_domain')
                   AND aa.source_url LIKE 'https://%'
                 ORDER BY ta.is_primary DESC, ta.position, ta.artwork_id DESC
                 LIMIT 1
            ) AS artwork_url
          FROM tracks t
         WHERE t.visibility_status='public'
           AND t.verification_status='verified'
           AND EXISTS (
                SELECT 1
                  FROM audio_sources s
                 WHERE s.track_id=t.id
                   AND s.availability_status='available'
                   AND s.rights_status IN ('licensed','public_domain')
                   AND (
                        (s.source_type='telegram' AND COALESCE(s.telegram_file_id,'')<>'')
                        OR s.source_url LIKE 'https://%'
                   )
           )
         ORDER BY t.id DESC
         LIMIT ?
        """,
        (result_limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_public_track_audio_source(catalog_conn, public_id: str) -> Optional[Dict[str, Any]]:
    """Resolve an approved audio source for a published track without exposing it in listings."""
    row = catalog_conn.execute(
        """
        SELECT s.id, s.source_type, s.source_url, s.telegram_file_id,
               s.mime_type, s.provider
          FROM tracks t
          JOIN audio_sources s ON s.track_id=t.id
         WHERE t.public_id=?
           AND t.visibility_status='public'
           AND t.verification_status='verified'
           AND s.availability_status='available'
           AND s.rights_status IN ('licensed','public_domain')
           AND (
                (s.source_type='telegram' AND COALESCE(s.telegram_file_id,'')<>'')
                OR s.source_url LIKE 'https://%'
           )
         ORDER BY CASE WHEN s.source_type='telegram' THEN 0 ELSE 1 END, s.id
         LIMIT 1
        """,
        (str(public_id or "").strip(),),
    ).fetchone()
    return dict(row) if row else None


def get_public_telegram_audio_source(catalog_conn, source_id: int) -> Optional[Dict[str, Any]]:
    """Re-check publication and source status each time a public stream is requested."""
    row = catalog_conn.execute(
        """
        SELECT s.telegram_file_id, s.mime_type
          FROM audio_sources s
          JOIN tracks t ON t.id=s.track_id
         WHERE s.id=?
           AND s.source_type='telegram'
           AND s.availability_status='available'
           AND s.rights_status IN ('licensed','public_domain')
           AND t.visibility_status='public'
           AND t.verification_status='verified'
         LIMIT 1
        """,
        (int(source_id),),
    ).fetchone()
    return dict(row) if row else None




def list_public_tracks(catalog_conn, *, limit: int = 40) -> List[Dict[str, Any]]:
    """List recently released public, verified tracks for shared discovery.

    Only catalog metadata is returned. Telegram file IDs, audio source rows,
    personal media ownership and stream URLs are intentionally excluded.
    """
    try:
        result_limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError, OverflowError):
        result_limit = 40

    rows = catalog_conn.execute(
        """
        SELECT
            t.public_id,
            t.title,
            t.version_label,
            t.version_type,
            t.duration_ms,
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
                SELECT a.public_id
                  FROM track_artists ta
                  JOIN artists a ON a.id=ta.artist_id
                 WHERE ta.track_id=t.id
                   AND ta.role='primary'
                   AND a.visibility_status='public'
                   AND a.verification_status='verified'
                 ORDER BY ta.position, a.name COLLATE NOCASE
                 LIMIT 1
            ) AS primary_artist_public_id,
            (
                SELECT a.name
                  FROM track_artists ta
                  JOIN artists a ON a.id=ta.artist_id
                 WHERE ta.track_id=t.id AND ta.role='primary'
                 ORDER BY ta.position, a.name COLLATE NOCASE
                 LIMIT 1
            ) AS primary_artist_name,
            (
                SELECT aa.source_url
                  FROM track_artworks ta
                  JOIN artwork_assets aa ON aa.id=ta.artwork_id
                 WHERE ta.track_id=t.id
                   AND aa.rights_status IN ('licensed','public_domain')
                   AND aa.source_url LIKE 'https://%'
                 ORDER BY ta.is_primary DESC, ta.position, ta.artwork_id DESC
                 LIMIT 1
            ) AS artwork_url,
            (
                SELECT r.public_id
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
                 ORDER BY CASE WHEN r.release_date IS NULL OR TRIM(r.release_date)='' THEN 1 ELSE 0 END,
                          r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_public_id,
            (
                SELECT r.title
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
                 ORDER BY CASE WHEN r.release_date IS NULL OR TRIM(r.release_date)='' THEN 1 ELSE 0 END,
                          r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_title,
            (
                SELECT r.release_date
                  FROM release_tracks rt
                  JOIN releases r ON r.id=rt.release_id
                 WHERE rt.track_id=t.id
                   AND r.visibility_status='public'
                   AND r.verification_status='verified'
                 ORDER BY CASE WHEN r.release_date IS NULL OR TRIM(r.release_date)='' THEN 1 ELSE 0 END,
                          r.release_date DESC, r.id DESC
                 LIMIT 1
            ) AS release_date
          FROM tracks t
         WHERE t.visibility_status='public'
           AND t.verification_status='verified'
         ORDER BY
           CASE WHEN (
               SELECT MAX(r.release_date)
                 FROM release_tracks rt
                 JOIN releases r ON r.id=rt.release_id
                WHERE rt.track_id=t.id
                  AND r.visibility_status='public'
                  AND r.verification_status='verified'
           ) IS NULL THEN 1 ELSE 0 END,
           (
               SELECT MAX(r.release_date)
                 FROM release_tracks rt
                 JOIN releases r ON r.id=rt.release_id
                WHERE rt.track_id=t.id
                  AND r.visibility_status='public'
                  AND r.verification_status='verified'
           ) DESC,
           t.id DESC
         LIMIT ?
        """,
        (result_limit,),
    ).fetchall()
    return [dict(row) for row in rows]
