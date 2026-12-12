"""Create private catalog drafts from successfully indexed audio tags.

Only exact normalized artist/release/track matches are reused. New entities
remain private and needs_review; the original personal Telegram source is
attached as an owner-specific audio source and is never exposed by public APIs.
"""
from __future__ import annotations

import re
import uuid
from urllib.parse import urlparse
from typing import Any, Dict, Optional, Tuple

from backend.catalog_indexer import normalize_tag_text


def _find_artist(conn, name: str) -> Tuple[Optional[int], bool, bool]:
    normalized = normalize_tag_text(name)
    if not normalized or normalized in {
        "unknown", "unknown artist", "various artists", "неизвестен",
        "неизвестно", "без исполнителя", "n a", "none", "null",
    }:
        return None, False, False

    rows = conn.execute(
        """SELECT DISTINCT a.id
             FROM artists a
            WHERE fx_casefold(a.name)=?
               OR EXISTS (
                    SELECT 1 FROM artist_aliases aa
                     WHERE aa.artist_id=a.id AND fx_casefold(aa.alias)=?
               )
            ORDER BY a.id
            LIMIT 3""",
        (normalized, normalized),
    ).fetchall()
    if len(rows) == 1:
        return int(rows[0]["id"]), True, False
    if len(rows) > 1:
        return None, False, True

    cursor = conn.execute(
        """INSERT INTO artists
           (public_id, name, artist_type, verification_status, visibility_status)
           VALUES (?, ?, 'unknown', 'needs_review', 'private')""",
        (str(uuid.uuid4()), str(name).strip()[:300]),
    )
    return int(cursor.lastrowid), False, False


def _get_or_create_track(conn, title: str, artist_id: Optional[int],
                         duration_ms: Optional[int]) -> Tuple[int, bool, str]:
    normalized = normalize_tag_text(title)
    if not normalized:
        raise ValueError("TRACK_TITLE_MISSING")

    rows = []
    if artist_id:
        if duration_ms:
            rows = conn.execute(
                """SELECT DISTINCT t.id FROM tracks t
                    JOIN track_artists ta ON ta.track_id=t.id
                   WHERE fx_casefold(t.title)=? AND ta.artist_id=?
                     AND (t.duration_ms IS NULL OR ABS(t.duration_ms-?)<=3000)
                   ORDER BY t.id LIMIT 3""",
                (normalized, artist_id, int(duration_ms)),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT DISTINCT t.id FROM tracks t
                    JOIN track_artists ta ON ta.track_id=t.id
                   WHERE fx_casefold(t.title)=? AND ta.artist_id=?
                   ORDER BY t.id LIMIT 3""",
                (normalized, artist_id),
            ).fetchall()

    if len(rows) == 1:
        return int(rows[0]["id"]), True, "matched"
    ambiguous = len(rows) > 1

    cursor = conn.execute(
        """INSERT INTO tracks
           (public_id, title, duration_ms, verification_status, visibility_status)
           VALUES (?, ?, ?, 'needs_review', 'private')""",
        (str(uuid.uuid4()), str(title).strip()[:300],
         int(duration_ms) if duration_ms else None),
    )
    track_id = int(cursor.lastrowid)
    if artist_id and not ambiguous:
        conn.execute(
            """INSERT OR IGNORE INTO track_artists(track_id, artist_id, role, position)
               VALUES (?, ?, 'primary', 0)""",
            (track_id, artist_id),
        )
    return track_id, False, "ambiguous" if ambiguous else "created"


def _attach_genre(conn, track_id: int, genre_name: str) -> None:
    name = str(genre_name or "").strip()[:120]
    normalized = normalize_tag_text(name)
    if not normalized:
        return
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    if not slug:
        slug = "genre-" + uuid.uuid5(uuid.NAMESPACE_URL, normalized).hex[:12]
    row = conn.execute(
        "SELECT id FROM genres WHERE slug=? OR fx_casefold(name)=? ORDER BY id LIMIT 1",
        (slug, normalized),
    ).fetchone()
    if row:
        genre_id = int(row["id"])
    else:
        cursor = conn.execute(
            "INSERT INTO genres(name, slug) VALUES (?, ?)",
            (name, slug[:120]),
        )
        genre_id = int(cursor.lastrowid)
    conn.execute(
        """INSERT OR IGNORE INTO track_genres(track_id, genre_id, is_primary, confidence, source_note)
           VALUES (?, ?, 1, 0.75, 'embedded audio tag')""",
        (track_id, genre_id),
    )


def _get_or_create_release(conn, title: str, artist_id: int,
                           year: Optional[str]) -> Tuple[Optional[int], bool, bool]:
    normalized = normalize_tag_text(title)
    rows = conn.execute(
        """SELECT DISTINCT r.id
             FROM releases r
             JOIN release_artists ra ON ra.release_id=r.id
            WHERE fx_casefold(r.title)=? AND ra.artist_id=?
            ORDER BY r.id LIMIT 3""",
        (normalized, artist_id),
    ).fetchall()
    if len(rows) == 1:
        return int(rows[0]["id"]), True, False
    if len(rows) > 1:
        return None, False, True

    cursor = conn.execute(
        """INSERT INTO releases
           (public_id, title, release_type, release_date, date_precision,
            verification_status, visibility_status)
           VALUES (?, ?, 'album', ?, ?, 'needs_review', 'private')""",
        (
            str(uuid.uuid4()),
            str(title).strip()[:300],
            str(year) if year else None,
            "year" if year else "unknown",
        ),
    )
    release_id = int(cursor.lastrowid)
    conn.execute(
        """INSERT OR IGNORE INTO release_artists(release_id, artist_id, role, position)
           VALUES (?, ?, 'primary', 0)""",
        (release_id, artist_id),
    )
    return release_id, False, False


def _attach_confirmed_apple_artwork(
    conn,
    *,
    track_id: int,
    release_id: Optional[int],
    metadata: Dict[str, Any],
) -> None:
    """Attach confirmed Apple album artwork to personal catalog entities only.

    The provider asset is marked not_cleared, so the public catalog API will
    not expose it. Personal audio rows may use it for the owner's library view.
    """
    enrichment = metadata.get("provider_enrichment")
    if not isinstance(enrichment, dict) or not enrichment.get("provider_verified"):
        return

    apple = enrichment.get("apple")
    musicbrainz = enrichment.get("musicbrainz")
    if not isinstance(apple, dict) or not isinstance(musicbrainz, dict):
        return
    if not apple.get("collection_id") or not musicbrainz.get("release_id"):
        return

    source_url = str(apple.get("artwork_url") or "").strip()
    if not source_url:
        return
    try:
        parsed = urlparse(source_url)
        host = (parsed.hostname or "").casefold()
    except ValueError:
        return
    if parsed.scheme != "https" or not (
        host.endswith(".apple.com") or host.endswith(".mzstatic.com")
    ):
        return

    # Apple may return a 100x100 thumbnail URL; use the larger store artwork
    # variant where the URL format supports it.
    source_url = source_url.replace("100x100bb", "600x600bb")
    provider_asset_id = str(apple.get("collection_id") or "").strip()
    artwork = conn.execute(
        """SELECT id FROM artwork_assets
             WHERE provider='Apple iTunes' AND provider_asset_id=?
             ORDER BY id LIMIT 1""",
        (provider_asset_id,),
    ).fetchone()
    if not artwork:
        artwork = conn.execute(
            """SELECT id FROM artwork_assets
                 WHERE provider='Apple iTunes' AND source_url=?
                 ORDER BY id LIMIT 1""",
            (source_url,),
        ).fetchone()

    if artwork:
        artwork_id = int(artwork["id"])
    else:
        artwork_id = int(conn.execute(
            """INSERT INTO artwork_assets
               (public_id, source_url, provider, provider_asset_id,
                rights_status, attribution)
               VALUES (?, ?, 'Apple iTunes', ?, 'not_cleared',
                       'Apple iTunes Search API; promotional artwork only; pair with Apple Music store link')""",
            (str(uuid.uuid4()), source_url, provider_asset_id),
        ).lastrowid)

    if release_id:
        release_primary = conn.execute(
            "SELECT 1 FROM release_artworks WHERE release_id=? AND is_primary=1 LIMIT 1",
            (int(release_id),),
        ).fetchone()
        conn.execute(
            """INSERT OR IGNORE INTO release_artworks
               (release_id, artwork_id, is_primary, manually_set, position)
               VALUES (?, ?, ?, 0, 100)""",
            (int(release_id), artwork_id, 0 if release_primary else 1),
        )

    track_primary = conn.execute(
        "SELECT 1 FROM track_artworks WHERE track_id=? AND is_primary=1 LIMIT 1",
        (int(track_id),),
    ).fetchone()
    conn.execute(
        """INSERT OR IGNORE INTO track_artworks
           (track_id, artwork_id, is_primary, manually_set, position)
           VALUES (?, ?, ?, 0, 100)""",
        (int(track_id), artwork_id, 0 if track_primary else 1),
    )

    # Keep the originating store/catalog links beside promotional artwork.
    external_links = (
        (
            "Apple Music",
            str(apple.get("collection_id") or "").strip(),
            str(apple.get("collection_url") or "").strip(),
        ),
        (
            "MusicBrainz",
            str(musicbrainz.get("release_id") or "").strip(),
            str(musicbrainz.get("release_url") or "").strip(),
        ),
    )
    for provider, external_id, external_url in external_links:
        try:
            parsed_link = urlparse(external_url)
            valid_url = parsed_link.scheme == "https" and bool(parsed_link.netloc)
        except ValueError:
            valid_url = False
        if not external_id or not valid_url:
            continue
        conn.execute(
            """INSERT OR IGNORE INTO release_external_ids
               (release_id, provider, external_id, external_url, match_status)
               VALUES (?, ?, ?, ?, 'confirmed')""",
            (int(release_id), provider, external_id, external_url),
        )


def build_catalog_entities_from_metadata(conn, media_id: int,
                                          metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Upsert private artist/track/release drafts and attach this owner's source."""
    conn.create_function("fx_casefold", 1, lambda value: normalize_tag_text(value))
    title = str(metadata.get("title") or "").strip()
    artist_name = str(metadata.get("artist") or "").strip()
    album_artist_name = str(metadata.get("album_artist") or artist_name).strip()
    album_name = str(metadata.get("album") or "").strip()
    confidence = float(metadata.get("index_confidence") or 0)

    if not title or confidence < 0.5:
        conn.execute(
            """UPDATE catalog_index_results
                  SET entity_build_status='needs_review',
                      entity_build_error='INSUFFICIENT_TAG_CONFIDENCE',
                      updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                WHERE media_id=?""",
            (int(media_id),),
        )
        conn.commit()
        return {"status": "needs_review"}

    created_any = False
    artist_id = None
    artist_public_id = None
    artist_ambiguous = False
    if artist_name:
        artist_id, artist_matched, artist_ambiguous = _find_artist(conn, artist_name)
        if artist_id:
            artist_row = conn.execute("SELECT public_id FROM artists WHERE id=?", (artist_id,)).fetchone()
            artist_public_id = artist_row["public_id"] if artist_row else None
            created_any = created_any or not artist_matched

    release_artist_id = artist_id
    release_artist_public_id = artist_public_id
    release_artist_ambiguous = False
    if album_artist_name and normalize_tag_text(album_artist_name) != normalize_tag_text(artist_name):
        release_artist_id, release_artist_matched, release_artist_ambiguous = _find_artist(conn, album_artist_name)
        artist_ambiguous = artist_ambiguous or release_artist_ambiguous
        if release_artist_id:
            release_artist_row = conn.execute(
                "SELECT public_id FROM artists WHERE id=?", (release_artist_id,)
            ).fetchone()
            release_artist_public_id = release_artist_row["public_id"] if release_artist_row else None
            created_any = created_any or not release_artist_matched

    if artist_ambiguous:
        error = "AMBIGUOUS_ARTIST_MATCH"
        conn.execute(
            """UPDATE catalog_index_results
                  SET artist_public_id=NULL, release_public_id=NULL, track_public_id=NULL,
                      entity_build_status='needs_review', entity_build_error=?,
                      updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                WHERE media_id=?""",
            (error, int(media_id)),
        )
        conn.commit()
        return {"status": "needs_review", "reason": error}

    duration_ms = metadata.get("duration_ms")
    track_id, track_matched, track_status = _get_or_create_track(
        conn, title, artist_id, duration_ms
    )
    created_any = created_any or not track_matched
    if metadata.get("genre"):
        _attach_genre(conn, track_id, metadata["genre"])

    track_row = conn.execute("SELECT public_id FROM tracks WHERE id=?", (track_id,)).fetchone()
    track_public_id = track_row["public_id"] if track_row else None
    release_id = None
    release_public_id = None
    release_matched = False
    release_ambiguous = False

    if album_name and release_artist_id:
        release_id, release_matched, release_ambiguous = _get_or_create_release(
            conn, album_name, release_artist_id, metadata.get("year")
        )
        if release_id:
            release_public_id_row = conn.execute(
                "SELECT public_id FROM releases WHERE id=?", (release_id,)
            ).fetchone()
            release_public_id = release_public_id_row["public_id"] if release_public_id_row else None
            created_any = created_any or not release_matched

            disc_number = max(1, int(metadata.get("disc_number") or 1))
            track_number = int(metadata.get("track_number") or 0)
            if track_number <= 0:
                current = conn.execute(
                    "SELECT COALESCE(MAX(track_number),0)+1 FROM release_tracks WHERE release_id=? AND disc_number=?",
                    (release_id, disc_number),
                ).fetchone()
                track_number = int(current[0])
            existing_link = conn.execute(
                "SELECT 1 FROM release_tracks WHERE release_id=? AND track_id=?",
                (release_id, track_id),
            ).fetchone()
            if not existing_link:
                occupied = conn.execute(
                    "SELECT 1 FROM release_tracks WHERE release_id=? AND disc_number=? AND track_number=?",
                    (release_id, disc_number, track_number),
                ).fetchone()
                if occupied:
                    current = conn.execute(
                        "SELECT COALESCE(MAX(track_number),0)+1 FROM release_tracks WHERE release_id=? AND disc_number=?",
                        (release_id, disc_number),
                    ).fetchone()
                    track_number = int(current[0])
                conn.execute(
                    """INSERT INTO release_tracks
                       (release_id, track_id, disc_number, track_number)
                       VALUES (?, ?, ?, ?)""",
                    (release_id, track_id, disc_number, track_number),
                )

    if release_id:
        _attach_confirmed_apple_artwork(
            conn,
            track_id=track_id,
            release_id=release_id,
            metadata=metadata,
        )

    source_reference = "fx-tg-media:{}".format(int(media_id))
    source = conn.execute(
        """SELECT id, track_id FROM audio_sources
            WHERE provider='FX Personal Media' AND external_source_id=?
            ORDER BY id LIMIT 1""",
        (source_reference,),
    ).fetchone()
    if source and int(source["track_id"]) != track_id:
        status = "needs_review"
        error = "SOURCE_ALREADY_LINKED_TO_ANOTHER_TRACK"
    else:
        if not source:
            conn.execute(
                """INSERT INTO audio_sources
                   (public_id, track_id, source_type, provider, external_source_id,
                    mime_type, file_size_bytes, bitrate_kbps, sample_rate_hz, duration_ms,
                    availability_status, rights_status)
                   VALUES (?, ?, 'telegram', 'FX Personal Media', ?, ?, ?, ?, ?, ?,
                           'available', 'personal')""",
                (
                    str(uuid.uuid4()), track_id, source_reference,
                    metadata.get("mime_type"),
                    metadata.get("file_size_bytes"),
                    metadata.get("bitrate_kbps"),
                    metadata.get("sample_rate_hz"),
                    duration_ms,
                ),
            )
        status = "needs_review" if (track_status == "ambiguous" or release_ambiguous) else (
            "created" if created_any else ("matched" if release_id else "track_only")
        )
        error = "AMBIGUOUS_TRACK_OR_RELEASE_MATCH" if status == "needs_review" else None

    conn.execute(
        """UPDATE catalog_index_results
              SET artist_public_id=?, release_public_id=?, track_public_id=?,
                  entity_build_status=?, entity_build_error=?,
                  updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
            WHERE media_id=?""",
        (
            artist_public_id if artist_public_id else release_artist_public_id,
            release_public_id, track_public_id, status, error, int(media_id),
        ),
    )
    conn.commit()
    return {
        "status": status,
        "artist_public_id": artist_public_id or release_artist_public_id,
        "release_public_id": release_public_id,
        "track_public_id": track_public_id,
    }
