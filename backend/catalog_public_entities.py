"""Read-only public artist and release cards for the FX catalog."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _safe_links(conn, table: str, owner_column: str, owner_id: int) -> List[Dict[str, str]]:
    # Table/column names are selected internally, never from request parameters.
    rows = conn.execute(
        f"""SELECT provider, external_url
              FROM {table}
             WHERE {owner_column}=? AND match_status='confirmed'
               AND external_url LIKE 'https://%'
             ORDER BY provider COLLATE NOCASE, id""",
        (owner_id,),
    ).fetchall()
    return [
        {"provider": str(row["provider"] or ""), "url": str(row["external_url"])}
        for row in rows
        if row["external_url"]
    ]


def _artwork_url(conn, table: str, owner_column: str, owner_id: int) -> Optional[str]:
    rows = conn.execute(
        f"""SELECT aa.source_url
              FROM {table} rel
              JOIN artwork_assets aa ON aa.id=rel.artwork_id
             WHERE rel.{owner_column}=?
               AND aa.rights_status IN ('licensed','public_domain')
             ORDER BY rel.is_primary DESC, rel.position, rel.artwork_id DESC
             LIMIT 1""",
        (owner_id,),
    ).fetchone()
    value = str(rows["source_url"] or "").strip() if rows else ""
    return value if value.startswith("https://") else None


def _public_track_rows(conn, where_sql: str, params: tuple) -> List[Dict[str, Any]]:
    rows = conn.execute(
        f"""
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
                 WHERE ta.track_id=t.id AND ta.role='primary'
                   AND a.visibility_status='public'
                   AND (a.(verification_status='verified' OR metadata_origin='audio_tags') OR a.metadata_origin='audio_tags')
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
                SELECT r.public_id FROM release_tracks rt
                JOIN releases r ON r.id=rt.release_id
                WHERE rt.track_id=t.id AND r.visibility_status='public'
                  AND (r.(verification_status='verified' OR metadata_origin='audio_tags') OR r.metadata_origin='audio_tags')
                ORDER BY r.release_date DESC, r.id DESC LIMIT 1
            ) AS release_public_id,
            (
                SELECT r.title FROM release_tracks rt
                JOIN releases r ON r.id=rt.release_id
                WHERE rt.track_id=t.id AND r.visibility_status='public'
                  AND (r.(verification_status='verified' OR metadata_origin='audio_tags') OR r.metadata_origin='audio_tags')
                ORDER BY r.release_date DESC, r.id DESC LIMIT 1
            ) AS release_title
          FROM tracks t
         WHERE t.visibility_status='public'
           AND (t.(verification_status='verified' OR metadata_origin='audio_tags') OR t.metadata_origin='audio_tags')
           AND {where_sql}
         ORDER BY t.title COLLATE NOCASE, t.id
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def get_public_artist(catalog_conn, public_id: str) -> Optional[Dict[str, Any]]:
    """Return one published artist and its published releases/tracks only."""
    row = catalog_conn.execute(
        """SELECT id, public_id, name, artist_type, disambiguation, description,
                  country_code, begin_date, end_date, verification_status, metadata_origin
             FROM artists
            WHERE public_id=? AND visibility_status='public'
              AND (verification_status='verified' OR metadata_origin='audio_tags')""",
        (str(public_id or "").strip(),),
    ).fetchone()
    if not row:
        return None

    artist = dict(row)
    artist_id = int(artist.pop("id"))
    artist["image_url"] = _artwork_url(catalog_conn, "artist_images", "artist_id", artist_id)
    artist["external_links"] = _safe_links(
        catalog_conn, "artist_external_ids", "artist_id", artist_id
    )
    aliases = catalog_conn.execute(
        """SELECT alias, locale, alias_type FROM artist_aliases
            WHERE artist_id=? ORDER BY alias COLLATE NOCASE LIMIT 30""",
        (artist_id,),
    ).fetchall()
    artist["aliases"] = [dict(alias) for alias in aliases]

    artist["releases"] = [
        dict(release) for release in catalog_conn.execute(
            """SELECT DISTINCT r.public_id, r.title, r.release_type, r.release_date, r.metadata_origin,
                      (
                        SELECT COUNT(*) FROM release_tracks rt2
                        JOIN tracks t2 ON t2.id=rt2.track_id
                        WHERE rt2.release_id=r.id AND t2.visibility_status='public'
                          AND (t2.(verification_status='verified' OR metadata_origin='audio_tags') OR t2.metadata_origin='audio_tags')
                      ) AS track_count,
                      (
                        SELECT aa.source_url FROM release_artworks ra2
                        JOIN artwork_assets aa ON aa.id=ra2.artwork_id
                        WHERE ra2.release_id=r.id
                          AND aa.rights_status IN ('licensed','public_domain')
                          AND aa.source_url LIKE 'https://%'
                        ORDER BY ra2.is_primary DESC, ra2.position, ra2.artwork_id DESC
                        LIMIT 1
                      ) AS artwork_url
                 FROM releases r
                WHERE r.visibility_status='public' AND (r.(verification_status='verified' OR metadata_origin='audio_tags') OR r.metadata_origin='audio_tags')
                  AND (
                    EXISTS (SELECT 1 FROM release_artists ra
                             WHERE ra.release_id=r.id AND ra.artist_id=?)
                    OR EXISTS (
                        SELECT 1 FROM release_tracks rt
                        JOIN track_artists ta ON ta.track_id=rt.track_id
                        WHERE rt.release_id=r.id AND ta.artist_id=?
                    )
                  )
                ORDER BY r.release_date DESC, r.title COLLATE NOCASE""",
            (artist_id, artist_id),
        ).fetchall()
    ]

    artist["tracks"] = _public_track_rows(
        catalog_conn,
        """EXISTS (SELECT 1 FROM track_artists ta
                    WHERE ta.track_id=t.id AND ta.artist_id=?)""",
        (artist_id,),
    )
    return artist


def get_public_release(catalog_conn, public_id: str) -> Optional[Dict[str, Any]]:
    """Return one published release and its published tracks/artist links only."""
    row = catalog_conn.execute(
        """SELECT id, public_id, title, release_type, release_date, date_precision,
                  country_code, label, catalog_number, disambiguation, verification_status, metadata_origin
             FROM releases
            WHERE public_id=? AND visibility_status='public'
              AND (verification_status='verified' OR metadata_origin='audio_tags')""",
        (str(public_id or "").strip(),),
    ).fetchone()
    if not row:
        return None

    release = dict(row)
    release_id = int(release.pop("id"))
    release["artwork_url"] = _artwork_url(
        catalog_conn, "release_artworks", "release_id", release_id
    )
    release["external_links"] = _safe_links(
        catalog_conn, "release_external_ids", "release_id", release_id
    )
    artist_rows = catalog_conn.execute(
        """SELECT DISTINCT a.public_id, a.name, a.artist_type, a.metadata_origin, a.verification_status,
                  CASE WHEN a.visibility_status='public'
                         AND (a.(verification_status='verified' OR metadata_origin='audio_tags') OR a.metadata_origin='audio_tags')
                       THEN a.public_id ELSE NULL END AS card_public_id,
                  MIN(ra.position) AS position
             FROM artists a
             JOIN (
                 SELECT artist_id, position FROM release_artists WHERE release_id=?
                 UNION
                 SELECT ta.artist_id, ta.position
                   FROM release_tracks rt
                   JOIN track_artists ta ON ta.track_id=rt.track_id
                  WHERE rt.release_id=?
             ) ra ON ra.artist_id=a.id
            GROUP BY a.id
            ORDER BY position, a.name COLLATE NOCASE""",
        (release_id, release_id),
    ).fetchall()
    release["artists"] = [
        {
            "public_id": item["card_public_id"],
            "name": item["name"],
            "artist_type": item["artist_type"],
        }
        for item in artist_rows
    ]

    tracks = catalog_conn.execute(
        """SELECT t.public_id, COALESCE(rt.track_title_override, t.title) AS title,
                  t.version_label, t.version_type, t.duration_ms, t.metadata_origin, t.verification_status,
                  rt.disc_number, rt.track_number,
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
                     WHERE ta.track_id=t.id AND ta.role='primary'
                       AND a.visibility_status='public'
                       AND (a.(verification_status='verified' OR metadata_origin='audio_tags') OR a.metadata_origin='audio_tags')
                     ORDER BY ta.position LIMIT 1
                  ) AS primary_artist_public_id,
                  (
                    SELECT aa.source_url FROM track_artworks ta
                    JOIN artwork_assets aa ON aa.id=ta.artwork_id
                    WHERE ta.track_id=t.id
                      AND aa.rights_status IN ('licensed','public_domain')
                      AND aa.source_url LIKE 'https://%'
                    ORDER BY ta.is_primary DESC, ta.position, ta.artwork_id DESC
                    LIMIT 1
                  ) AS artwork_url
             FROM release_tracks rt
             JOIN tracks t ON t.id=rt.track_id
            WHERE rt.release_id=?
              AND t.visibility_status='public'
              AND (t.(verification_status='verified' OR metadata_origin='audio_tags') OR t.metadata_origin='audio_tags')
            ORDER BY rt.disc_number, rt.track_number, rt.id""",
        (release_id,),
    ).fetchall()
    release["tracks"] = [dict(track) for track in tracks]
    return release


def list_public_releases(catalog_conn, *, limit: int = 16) -> List[Dict[str, Any]]:
    """List recent published releases for public discovery surfaces.

    Only explicitly public, editorially verified releases are included. Cover
    URLs are exposed only for HTTPS artwork marked licensed or public domain.
    Track counts include only tracks that are also public and verified.
    """
    try:
        result_limit = max(1, min(int(limit), 30))
    except (TypeError, ValueError, OverflowError):
        result_limit = 16

    rows = catalog_conn.execute(
        """
        SELECT
            r.public_id,
            r.title,
            r.release_type,
            r.release_date,
            r.metadata_origin,
            COALESCE(
                (
                    SELECT a.name
                      FROM release_artists ra
                      JOIN artists a ON a.id=ra.artist_id
                     WHERE ra.release_id=r.id
                     ORDER BY CASE WHEN ra.role='primary' THEN 0 ELSE 1 END,
                              ra.position, a.name COLLATE NOCASE
                     LIMIT 1
                ),
                (
                    SELECT a.name
                      FROM release_tracks rt
                      JOIN track_artists ta ON ta.track_id=rt.track_id
                      JOIN artists a ON a.id=ta.artist_id
                     WHERE rt.release_id=r.id
                     ORDER BY CASE WHEN ta.role='primary' THEN 0 ELSE 1 END,
                              ta.position, a.name COLLATE NOCASE
                     LIMIT 1
                )
            ) AS artist_name,
            COALESCE(
                (
                    SELECT a.public_id
                      FROM release_artists ra
                      JOIN artists a ON a.id=ra.artist_id
                     WHERE ra.release_id=r.id
                       AND a.visibility_status='public'
                       AND (a.(verification_status='verified' OR metadata_origin='audio_tags') OR a.metadata_origin='audio_tags')
                     ORDER BY CASE WHEN ra.role='primary' THEN 0 ELSE 1 END,
                              ra.position, a.name COLLATE NOCASE
                     LIMIT 1
                ),
                (
                    SELECT a.public_id
                      FROM release_tracks rt
                      JOIN track_artists ta ON ta.track_id=rt.track_id
                      JOIN artists a ON a.id=ta.artist_id
                     WHERE rt.release_id=r.id
                       AND a.visibility_status='public'
                       AND (a.(verification_status='verified' OR metadata_origin='audio_tags') OR a.metadata_origin='audio_tags')
                     ORDER BY CASE WHEN ta.role='primary' THEN 0 ELSE 1 END,
                              ta.position, a.name COLLATE NOCASE
                     LIMIT 1
                )
            ) AS artist_public_id,
            (
                SELECT aa.source_url
                  FROM release_artworks ra
                  JOIN artwork_assets aa ON aa.id=ra.artwork_id
                 WHERE ra.release_id=r.id
                   AND aa.rights_status IN ('licensed','public_domain')
                   AND aa.source_url LIKE 'https://%'
                 ORDER BY ra.is_primary DESC, ra.position, ra.artwork_id DESC
                 LIMIT 1
            ) AS artwork_url,
            (
                SELECT COUNT(*)
                  FROM release_tracks rt
                  JOIN tracks t ON t.id=rt.track_id
                 WHERE rt.release_id=r.id
                   AND t.visibility_status='public'
                   AND (t.(verification_status='verified' OR metadata_origin='audio_tags') OR t.metadata_origin='audio_tags')
            ) AS track_count
          FROM releases r
         WHERE r.visibility_status='public'
           AND (r.(verification_status='verified' OR metadata_origin='audio_tags') OR r.metadata_origin='audio_tags')
         ORDER BY
           CASE WHEN r.release_date IS NULL OR TRIM(r.release_date)='' THEN 1 ELSE 0 END,
           r.release_date DESC,
           r.id DESC
         LIMIT ?
        """,
        (result_limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def lookup_public_collection_artists(
    catalog_conn,
    *,
    names: Optional[List[str]] = None,
    public_ids: Optional[List[str]] = None,
    releases_per_artist: int = 3,
) -> List[Dict[str, Any]]:
    """Resolve a user's Collection artist labels to public FX artists.

    Only explicitly public and editorially verified artists/releases are
    returned. This lookup never reads user, Telegram-media or audio-source rows.
    """
    clean_names: List[str] = []
    seen_names = set()
    for value in names or []:
        label = str(value or "").strip()[:160]
        key = label.casefold()
        if label and key not in seen_names and len(clean_names) < 240:
            seen_names.add(key)
            clean_names.append(label)

    clean_ids: List[str] = []
    seen_ids = set()
    for value in public_ids or []:
        public_id = str(value or "").strip()[:100]
        if public_id and public_id not in seen_ids and len(clean_ids) < 240:
            seen_ids.add(public_id)
            clean_ids.append(public_id)

    if not clean_names and not clean_ids:
        return []

    try:
        release_limit = max(1, min(int(releases_per_artist), 5))
    except (TypeError, ValueError, OverflowError):
        release_limit = 3

    catalog_conn.create_function(
        "fx_casefold", 1, lambda value: str(value or "").casefold()
    )
    clauses = []
    params: List[Any] = []
    if clean_ids:
        clauses.append("a.public_id IN ({})".format(",".join("?" for _ in clean_ids)))
        params.extend(clean_ids)
    if clean_names:
        placeholders = ",".join("?" for _ in clean_names)
        clauses.append(
            "(fx_casefold(a.name) IN ({}) OR EXISTS ("
            "SELECT 1 FROM artist_aliases aa WHERE aa.artist_id=a.id "
            "AND fx_casefold(aa.alias) IN ({})))".format(placeholders, placeholders)
        )
        folded_names = [name.casefold() for name in clean_names]
        params.extend(folded_names)
        params.extend(folded_names)

    rows = catalog_conn.execute(
        """
        SELECT a.id, a.public_id, a.name, a.artist_type, a.metadata_origin, a.verification_status,
               (
                 SELECT aa.source_url
                   FROM artist_images ai
                   JOIN artwork_assets aa ON aa.id=ai.artwork_id
                  WHERE ai.artist_id=a.id
                    AND aa.rights_status IN ('licensed','public_domain')
                    AND aa.source_url LIKE 'https://%'
                  ORDER BY ai.is_primary DESC, ai.position, ai.artwork_id DESC
                  LIMIT 1
               ) AS image_url
          FROM artists a
         WHERE a.visibility_status='public'
           AND (a.(verification_status='verified' OR metadata_origin='audio_tags') OR a.metadata_origin='audio_tags')
           AND ({})
         ORDER BY a.name COLLATE NOCASE, a.id
        """.format(" OR ".join(clauses)),
        params,
    ).fetchall()

    results: List[Dict[str, Any]] = []
    for row in rows:
        artist_id = int(row["id"])
        artist = {
            "public_id": row["public_id"],
            "name": row["name"],
            "artist_type": row["artist_type"],
            "image_url": row["image_url"],
            "matched_names": [],
            "latest_releases": [],
        }

        alias_rows = catalog_conn.execute(
            "SELECT alias FROM artist_aliases WHERE artist_id=?",
            (artist_id,),
        ).fetchall()
        known_names = {str(row["name"] or "").casefold()}
        known_names.update(str(alias["alias"] or "").casefold() for alias in alias_rows)
        artist["matched_names"] = [
            name for name in clean_names if name.casefold() in known_names
        ]
        if artist["public_id"] in clean_ids:
            artist["matched_public_ids"] = [artist["public_id"]]
        else:
            artist["matched_public_ids"] = []

        release_rows = catalog_conn.execute(
            """
            SELECT r.public_id, r.title, r.release_type, r.release_date, r.metadata_origin,
                   (
                     SELECT aa.source_url
                       FROM release_artworks ra
                       JOIN artwork_assets aa ON aa.id=ra.artwork_id
                      WHERE ra.release_id=r.id
                        AND aa.rights_status IN ('licensed','public_domain')
                        AND aa.source_url LIKE 'https://%'
                      ORDER BY ra.is_primary DESC, ra.position, ra.artwork_id DESC
                      LIMIT 1
                   ) AS artwork_url,
                   (
                     SELECT COUNT(*)
                       FROM release_tracks rt2
                       JOIN tracks t2 ON t2.id=rt2.track_id
                      WHERE rt2.release_id=r.id
                        AND t2.visibility_status='public'
                        AND (t2.(verification_status='verified' OR metadata_origin='audio_tags') OR t2.metadata_origin='audio_tags')
                   ) AS track_count
              FROM releases r
             WHERE r.visibility_status='public'
               AND (r.(verification_status='verified' OR metadata_origin='audio_tags') OR r.metadata_origin='audio_tags')
               AND (
                    EXISTS (
                        SELECT 1 FROM release_artists ra
                         WHERE ra.release_id=r.id AND ra.artist_id=?
                    )
                    OR EXISTS (
                        SELECT 1 FROM release_tracks rt
                        JOIN track_artists ta ON ta.track_id=rt.track_id
                         WHERE rt.release_id=r.id AND ta.artist_id=?
                    )
               )
             ORDER BY
               CASE WHEN r.release_date IS NULL OR TRIM(r.release_date)='' THEN 1 ELSE 0 END,
               r.release_date DESC, r.id DESC
             LIMIT ?
            """,
            (artist_id, artist_id, release_limit),
        ).fetchall()
        artist["latest_releases"] = [
            {
                **dict(release),
                "artist_name": row["name"],
                "artist_public_id": row["public_id"],
            }
            for release in release_rows
        ]
        results.append(artist)

    return results
