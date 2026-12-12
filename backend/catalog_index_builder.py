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


def _find_artist_by_musicbrainz_id(conn, artist_id: str) -> Optional[int]:
    value = str(artist_id or "").strip()
    if not value:
        return None
    row = conn.execute(
        """SELECT artist_id FROM artist_external_ids
             WHERE provider='MusicBrainz' AND external_id=?
               AND match_status='confirmed'
             ORDER BY id LIMIT 1""",
        (value,),
    ).fetchone()
    return int(row["artist_id"]) if row else None


def _safe_https_url(value: Any) -> Optional[str]:
    url = str(value or "").strip()
    if not url:
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    return url if parsed.scheme == "https" and parsed.netloc else None


def _artist_type_from_provider(value: Any) -> str:
    kind = str(value or "").strip().casefold()
    return {
        "person": "person",
        "group": "group",
        "orchestra": "orchestra",
        "character": "other",
        "choir": "other",
    }.get(kind, "unknown")


def _attach_confirmed_artist_profile(
    conn,
    artist_id: int,
    profile: Dict[str, Any],
    apple: Dict[str, Any],
) -> bool:
    """Promote only an artist whose exact track match was confirmed by both providers."""
    musicbrainz_id = str(profile.get("musicbrainz_id") or "").strip()
    artist_name = str(profile.get("name") or "").strip()
    apple_id = str(apple.get("artist_id") or "").strip()
    if not musicbrainz_id or not apple_id or not artist_name:
        return False

    current = conn.execute(
        """SELECT verification_status FROM artists WHERE id=?""",
        (int(artist_id),),
    ).fetchone()
    if not current or current["verification_status"] == "rejected":
        return False

    for provider, external_id in (
        ("MusicBrainz", musicbrainz_id),
        ("Apple Music", apple_id),
    ):
        existing = conn.execute(
            """SELECT artist_id, match_status FROM artist_external_ids
                 WHERE provider=? AND external_id=? LIMIT 1""",
            (provider, external_id),
        ).fetchone()
        if existing and (
            int(existing["artist_id"]) != int(artist_id)
            or existing["match_status"] == "rejected"
        ):
            return False

    artist_type = _artist_type_from_provider(profile.get("type"))
    country_code = str(profile.get("country_code") or "").strip().upper()
    if len(country_code) != 2:
        country_code = ""
    begin_date = str(profile.get("begin_date") or "").strip()[:20]
    end_date = str(profile.get("end_date") or "").strip()[:20]
    disambiguation = str(profile.get("disambiguation") or "").strip()[:300]
    sort_name = str(profile.get("sort_name") or artist_name).strip()[:300]

    conn.execute(
        """UPDATE artists
              SET sort_name=COALESCE(NULLIF(sort_name,''), ?),
                  artist_type=CASE WHEN artist_type='unknown' AND ?<>''
                                   THEN ? ELSE artist_type END,
                  disambiguation=COALESCE(NULLIF(disambiguation,''), NULLIF(?,'')),
                  country_code=COALESCE(NULLIF(country_code,''), NULLIF(?,'')),
                  begin_date=COALESCE(NULLIF(begin_date,''), NULLIF(?,'')),
                  end_date=COALESCE(NULLIF(end_date,''), NULLIF(?,'')),
                  verification_status='verified',
                  visibility_status='public',
                  updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
            WHERE id=? AND verification_status<>'rejected'""",
        (
            sort_name, artist_type, artist_type, disambiguation,
            country_code, begin_date, end_date, int(artist_id),
        ),
    )

    external_links = [
        (
            "MusicBrainz",
            musicbrainz_id,
            _safe_https_url(profile.get("musicbrainz_url"))
            or "https://musicbrainz.org/artist/{}".format(musicbrainz_id),
        ),
        (
            "Apple Music",
            apple_id,
            _safe_https_url(apple.get("artist_url")),
        ),
    ]
    for relation in profile.get("links", []) if isinstance(profile.get("links"), list) else []:
        if not isinstance(relation, dict):
            continue
        url = _safe_https_url(relation.get("url"))
        if not url:
            continue
        label = str(relation.get("type") or "MusicBrainz link").strip()[:70]
        external_links.append(("MusicBrainz · " + label, url, url))

    for provider, external_id, external_url in external_links:
        if not external_id or not external_url:
            continue
        conn.execute(
            """INSERT INTO artist_external_ids
               (artist_id, provider, external_id, external_url, match_status)
               VALUES (?, ?, ?, ?, 'confirmed')
               ON CONFLICT(provider, external_id) DO UPDATE SET
                   external_url=excluded.external_url,
                   match_status=CASE
                       WHEN artist_external_ids.artist_id=excluded.artist_id
                       THEN 'confirmed' ELSE artist_external_ids.match_status END
               WHERE artist_external_ids.artist_id=excluded.artist_id""",
            (int(artist_id), provider, str(external_id)[:1000], external_url),
        )

    for alias in profile.get("aliases", []) if isinstance(profile.get("aliases"), list) else []:
        if not isinstance(alias, dict):
            continue
        name = str(alias.get("name") or "").strip()[:300]
        if not name or normalize_tag_text(name) == normalize_tag_text(artist_name):
            continue
        raw_type = str(alias.get("type") or "").casefold()
        alias_type = (
            "former_name" if "former" in raw_type else
            "transliteration" if "translit" in raw_type else
            "short_name" if "short" in raw_type else
            "stage_name" if "artist" in raw_type or "stage" in raw_type else
            "other"
        )
        conn.execute(
            """INSERT OR IGNORE INTO artist_aliases
               (artist_id, alias, locale, alias_type, source_url)
               VALUES (?, ?, ?, ?, ?)""",
            (
                int(artist_id), name,
                str(alias.get("locale") or "")[:20] or None,
                alias_type,
                "https://musicbrainz.org/artist/{}".format(musicbrainz_id),
            ),
        )

    genres = [
        item for item in (profile.get("genres") or [])
        if isinstance(item, dict) and str(item.get("name") or "").strip()
    ][:12]
    # Reassign the primary marker deterministically when provider tag order changes.
    conn.execute(
        "UPDATE artist_genres SET is_primary=0 WHERE artist_id=?",
        (int(artist_id),),
    )
    for position, item in enumerate(genres):
        name = str(item.get("name") or "").strip()[:120]
        normalized = normalize_tag_text(name)
        if not normalized:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
        if not slug:
            slug = "genre-" + uuid.uuid5(uuid.NAMESPACE_URL, normalized).hex[:12]
        genre_row = conn.execute(
            "SELECT id FROM genres WHERE slug=? OR fx_casefold(name)=? ORDER BY id LIMIT 1",
            (slug[:120], normalized),
        ).fetchone()
        if genre_row:
            genre_id = int(genre_row["id"])
        else:
            genre_id = int(conn.execute(
                "INSERT INTO genres(name, slug) VALUES (?, ?)",
                (name, slug[:120]),
            ).lastrowid)
        try:
            count = max(0, int(item.get("count") or 0))
        except (TypeError, ValueError, OverflowError):
            count = 0
        confidence = min(0.75, 0.55 + min(count, 100) / 500)
        conn.execute(
            """INSERT INTO artist_genres
               (artist_id, genre_id, is_primary, confidence, source_note)
               VALUES (?, ?, ?, ?, 'MusicBrainz community genre/tag')
               ON CONFLICT(artist_id, genre_id) DO UPDATE SET
                   is_primary=excluded.is_primary,
                   confidence=MAX(COALESCE(artist_genres.confidence,0), excluded.confidence),
                   source_note=excluded.source_note""",
            (int(artist_id), genre_id, 1 if position == 0 else 0, confidence),
        )

    profile_url = "https://musicbrainz.org/artist/{}".format(musicbrainz_id)
    for field_name, field_value in (
        ("name", artist_name),
        ("artist_type", artist_type),
        ("country_code", country_code),
        ("begin_date", begin_date),
        ("end_date", end_date),
        ("disambiguation", disambiguation),
    ):
        if not field_value:
            continue
        conn.execute(
            """INSERT INTO metadata_provenance
               (entity_type, entity_id, field_name, source_type, source_name,
                source_url, confidence, verification_status, checked_at)
               VALUES ('artist', ?, ?, 'external_api', 'MusicBrainz',
                       ?, 0.95, 'confirmed', strftime('%Y-%m-%dT%H:%M:%fZ','now'))""",
            (int(artist_id), field_name, profile_url),
        )
    return True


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
    enrichment = metadata.get("provider_enrichment")
    enrichment = enrichment if isinstance(enrichment, dict) else {}
    artist_profile = enrichment.get("artist_profile")
    artist_profile = artist_profile if (
        enrichment.get("artist_profile_verified") and isinstance(artist_profile, dict)
    ) else None
    apple_profile = enrichment.get("apple")
    apple_profile = apple_profile if isinstance(apple_profile, dict) else {}

    if artist_name:
        matched_external_id = (
            _find_artist_by_musicbrainz_id(conn, artist_profile.get("musicbrainz_id"))
            if artist_profile else None
        )
        if matched_external_id:
            artist_id, artist_matched, artist_ambiguous = matched_external_id, True, False
        else:
            artist_id, artist_matched, artist_ambiguous = _find_artist(conn, artist_name)
        if artist_id and artist_profile:
            if not _attach_confirmed_artist_profile(
                conn, artist_id, artist_profile, apple_profile
            ):
                artist_ambiguous = True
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
