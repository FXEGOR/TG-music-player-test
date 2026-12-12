"""Conservative dual-source music metadata lookup (Apple/iTunes + MusicBrainz)."""
from __future__ import annotations

import hashlib
import json
import time
import unicodedata
from typing import Any, Dict, List, Optional, Tuple


ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
ITUNES_LOOKUP_URL = "https://itunes.apple.com/lookup"
MUSICBRAINZ_RECORDING_URL = "https://musicbrainz.org/ws/2/recording"
MUSICBRAINZ_ARTIST_URL = "https://musicbrainz.org/ws/2/artist"
MUSICBRAINZ_USER_AGENT = (
    "FXMusicPlayer/0.1 (https://github.com/FXEGOR/TG-music-player-test)"
)


class ProviderUnavailable(RuntimeError):
    """A provider is temporarily unavailable; the job should be retried."""


def _normalized(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return "".join(char for char in text if char.isalnum())


def _cache_key(url: str, params: Dict[str, Any]) -> str:
    payload = json.dumps(
        {"url": url, "params": params},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _reserve_provider_slot(conn, provider: str, interval_seconds: float) -> None:
    """Reserve a global per-provider request slot using SQLite, across processes."""
    conn.execute("BEGIN IMMEDIATE")
    row = conn.execute(
        "SELECT next_slot_at FROM catalog_provider_request_state WHERE provider=?",
        (provider,),
    ).fetchone()
    now = time.time()
    slot = max(now, float(row["next_slot_at"]) if row else now)
    conn.execute(
        """INSERT INTO catalog_provider_request_state(provider, next_slot_at)
           VALUES (?, ?)
           ON CONFLICT(provider) DO UPDATE SET next_slot_at=excluded.next_slot_at""",
        (provider, slot + max(0.0, float(interval_seconds))),
    )
    conn.commit()
    wait = slot - now
    if wait > 0:
        time.sleep(min(wait, 30.0))


def _get_json(
    conn,
    *,
    provider: str,
    url: str,
    params: Dict[str, Any],
    session,
    proxies=None,
    headers: Optional[Dict[str, str]] = None,
    interval_seconds: float = 0.0,
    cache_ttl_seconds: int = 30 * 24 * 60 * 60,
) -> Dict[str, Any]:
    key = _cache_key(url, params)
    now = time.time()
    cached = conn.execute(
        """SELECT response_json FROM catalog_provider_cache
             WHERE provider=? AND cache_key=? AND expires_at>?""",
        (provider, key, now),
    ).fetchone()
    if cached:
        try:
            value = json.loads(cached["response_json"])
            if isinstance(value, dict):
                return value
        except (TypeError, ValueError):
            pass

    _reserve_provider_slot(conn, provider, interval_seconds)
    try:
        response = session.get(
            url,
            params=params,
            headers=headers or {},
            proxies=proxies,
            timeout=(4.0, 9.0),
        )
    except Exception as exc:
        raise ProviderUnavailable("{} request failed ({})".format(
            provider, type(exc).__name__
        )) from exc

    if response.status_code in {408, 425, 429, 500, 502, 503, 504}:
        raise ProviderUnavailable("{} returned HTTP {}".format(
            provider, response.status_code
        ))
    if response.status_code == 404:
        return {}
    try:
        response.raise_for_status()
        value = response.json()
    except Exception as exc:
        raise ProviderUnavailable("{} returned an unreadable response".format(
            provider
        )) from exc
    if not isinstance(value, dict):
        raise ProviderUnavailable("{} returned an unexpected response".format(
            provider
        ))

    fetched_at = time.time()
    conn.execute(
        """INSERT INTO catalog_provider_cache
           (provider, cache_key, response_json, fetched_at, expires_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(provider, cache_key) DO UPDATE SET
               response_json=excluded.response_json,
               fetched_at=excluded.fetched_at,
               expires_at=excluded.expires_at""",
        (
            provider,
            key,
            json.dumps(value, ensure_ascii=False, separators=(",", ":")),
            fetched_at,
            fetched_at + max(60, int(cache_ttl_seconds)),
        ),
    )
    conn.commit()
    return value


def _duration_matches(local_ms: Optional[int], provider_ms: Optional[int]) -> Tuple[bool, Optional[int]]:
    if local_ms is None or provider_ms is None:
        return True, None
    try:
        difference = abs(int(local_ms) - int(provider_ms))
    except (TypeError, ValueError, OverflowError):
        return True, None
    return difference <= 8000, difference


def _choose_itunes_track(
    results: List[Dict[str, Any]], metadata: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    title = _normalized(metadata.get("title"))
    artist = _normalized(metadata.get("artist") or metadata.get("album_artist"))
    album = _normalized(metadata.get("album"))
    if not title or not artist:
        return None

    candidates = []
    for item in results:
        if not isinstance(item, dict) or item.get("wrapperType") != "track":
            continue
        if _normalized(item.get("trackName")) != title:
            continue
        if _normalized(item.get("artistName")) != artist:
            continue
        if album and _normalized(item.get("collectionName")) != album:
            continue

        duration_ok, duration_difference = _duration_matches(
            metadata.get("duration_ms"), item.get("trackTimeMillis")
        )
        if not duration_ok:
            continue
        candidates.append((duration_difference if duration_difference is not None else 999999, item))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0])
    if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
        same_collection = (
            candidates[0][1].get("collectionId")
            == candidates[1][1].get("collectionId")
        )
        if not same_collection:
            return None
    return candidates[0][1]


def _musicbrainz_artist_names(credits: Any) -> List[str]:
    names = []
    if not isinstance(credits, list):
        return names
    for credit in credits:
        if not isinstance(credit, dict):
            continue
        artist = credit.get("artist")
        name = credit.get("name")
        if not name and isinstance(artist, dict):
            name = artist.get("name")
        normalized = _normalized(name)
        if normalized and normalized not in names:
            names.append(normalized)
    return names


def _choose_musicbrainz_artist_credit(credits: Any, expected_name: str) -> Optional[Dict[str, str]]:
    """Return the exact artist credit and MusicBrainz ID for the requested artist."""
    expected = _normalized(expected_name)
    if not expected or not isinstance(credits, list):
        return None
    matches = []
    for credit in credits:
        if not isinstance(credit, dict):
            continue
        artist = credit.get("artist")
        if not isinstance(artist, dict):
            continue
        name = str(artist.get("name") or credit.get("name") or "").strip()
        artist_id = str(artist.get("id") or "").strip()
        if artist_id and _normalized(name) == expected:
            matches.append({"id": artist_id, "name": name})
    unique = {(item["id"], _normalized(item["name"])): item for item in matches}
    if len(unique) != 1:
        return None
    return next(iter(unique.values()))


def _musicbrainz_artist_profile(
    conn,
    artist_credit: Dict[str, str],
    *,
    session,
    proxies=None,
) -> Optional[Dict[str, Any]]:
    """Load a cached MusicBrainz artist profile and keep only safe factual fields."""
    artist_id = str(artist_credit.get("id") or "").strip()
    if not artist_id:
        return None
    payload = _get_json(
        conn,
        provider="musicbrainz",
        url="{}/{}".format(MUSICBRAINZ_ARTIST_URL, artist_id),
        params={"fmt": "json", "inc": "aliases+url-rels+genres+tags"},
        session=session,
        proxies=proxies,
        headers={"User-Agent": MUSICBRAINZ_USER_AGENT, "Accept": "application/json"},
        interval_seconds=1.05,
        cache_ttl_seconds=90 * 24 * 60 * 60,
    )
    name = str(payload.get("name") or "").strip()
    if not name or _normalized(name) != _normalized(artist_credit.get("name")):
        return None

    lifespan = payload.get("life-span") if isinstance(payload.get("life-span"), dict) else {}
    aliases = []
    for alias in payload.get("aliases", []) if isinstance(payload.get("aliases"), list) else []:
        if not isinstance(alias, dict):
            continue
        alias_name = str(alias.get("name") or "").strip()
        if not alias_name or _normalized(alias_name) == _normalized(name):
            continue
        aliases.append({
            "name": alias_name[:300],
            "locale": str(alias.get("locale") or "")[:20],
            "type": str(alias.get("type") or "")[:40],
        })
        if len(aliases) >= 30:
            break

    source_genres = payload.get("genres")
    if not isinstance(source_genres, list) or not source_genres:
        source_genres = payload.get("tags")
    genres = []
    seen_genres = set()
    for item in source_genres if isinstance(source_genres, list) else []:
        if not isinstance(item, dict):
            continue
        genre = str(item.get("name") or "").strip()
        key = _normalized(genre)
        if not key or key in seen_genres:
            continue
        seen_genres.add(key)
        try:
            count = int(item.get("count") or 0)
        except (TypeError, ValueError, OverflowError):
            count = 0
        genres.append({"name": genre[:120], "count": max(0, count)})
    genres.sort(key=lambda item: (-item["count"], _normalized(item["name"])))
    genres = genres[:12]

    links = []
    seen_links = set()
    for relation in payload.get("relations", []) if isinstance(payload.get("relations"), list) else []:
        if not isinstance(relation, dict):
            continue
        url_data = relation.get("url")
        resource = str(url_data.get("resource") or "").strip() if isinstance(url_data, dict) else ""
        if not resource.startswith("https://") or resource in seen_links:
            continue
        seen_links.add(resource)
        links.append({
            "type": str(relation.get("type") or "external")[:80],
            "url": resource[:1000],
        })
        if len(links) >= 30:
            break

    country = str(payload.get("country") or "").strip().upper()
    return {
        "musicbrainz_id": artist_id,
        "musicbrainz_url": "https://musicbrainz.org/artist/{}".format(artist_id),
        "name": name[:300],
        "sort_name": str(payload.get("sort-name") or name)[:300],
        "type": str(payload.get("type") or "")[:40],
        "disambiguation": str(payload.get("disambiguation") or "")[:300],
        "country_code": country if len(country) == 2 else "",
        "begin_date": str(lifespan.get("begin") or "")[:20],
        "end_date": str(lifespan.get("end") or "")[:20],
        "ended": bool(lifespan.get("ended")),
        "aliases": aliases,
        "genres": genres,
        "links": links,
    }


def _choose_musicbrainz_recording(
    payload: Dict[str, Any],
    metadata: Dict[str, Any],
    itunes_collection_name: str,
) -> Optional[Dict[str, Any]]:
    title = _normalized(metadata.get("title"))
    artist = _normalized(metadata.get("artist") or metadata.get("album_artist"))
    if not title or not artist:
        return None

    recordings = payload.get("recordings")
    if not isinstance(recordings, list):
        return None

    candidates = []
    for item in recordings:
        if not isinstance(item, dict) or _normalized(item.get("title")) != title:
            continue
        artist_names = _musicbrainz_artist_names(item.get("artist-credit"))
        if artist not in artist_names:
            continue
        try:
            score = int(item.get("score") or 0)
        except (TypeError, ValueError, OverflowError):
            score = 0
        if score < 90:
            continue

        duration_ok, duration_difference = _duration_matches(
            metadata.get("duration_ms"), item.get("length")
        )
        if not duration_ok:
            continue

        releases = item.get("releases") or item.get("release-list") or []
        if not isinstance(releases, list):
            releases = []
        release_target = _normalized(itunes_collection_name or metadata.get("album"))
        matching_releases = [
            release for release in releases
            if isinstance(release, dict)
            and release_target
            and _normalized(release.get("title")) == release_target
        ]
        if matching_releases:
            chosen_release = matching_releases[0]
        elif not release_target and len(releases) == 1 and isinstance(releases[0], dict):
            chosen_release = releases[0]
        else:
            chosen_release = None

        candidates.append((
            score,
            duration_difference if duration_difference is not None else 999999,
            item,
            chosen_release,
        ))

    if not candidates:
        return None
    candidates.sort(key=lambda row: (-row[0], row[1]))
    best = candidates[0]
    if len(candidates) > 1 and candidates[0][:2] == candidates[1][:2]:
        if (candidates[0][2].get("id") != candidates[1][2].get("id")):
            return None
    return {
        "recording": best[2],
        "release": best[3],
    }


def lookup_dual_source_metadata(
    conn,
    metadata: Dict[str, Any],
    *,
    session,
    proxies=None,
    itunes_country: str = "US",
) -> Dict[str, Any]:
    """Look up one track; only cross-provider exact matches are marked verified."""
    title = str(metadata.get("title") or "").strip()
    artist = str(metadata.get("artist") or metadata.get("album_artist") or "").strip()
    if not title or not artist:
        return {"status": "not_found", "provider_verified": False}

    search_params = {
        "term": "{} {}".format(artist, title),
        "entity": "song",
        "limit": 10,
        "country": (str(itunes_country or "US").strip().upper()[:2] or "US"),
    }
    itunes_search = _get_json(
        conn,
        provider="apple_itunes",
        url=ITUNES_SEARCH_URL,
        params=search_params,
        session=session,
        proxies=proxies,
        headers={"User-Agent": "FXMusicPlayer/0.1"},
        interval_seconds=3.1,
    )
    itunes_track = _choose_itunes_track(
        itunes_search.get("results") if isinstance(itunes_search.get("results"), list) else [],
        metadata,
    )

    mb_params = {
        "query": 'recording:"{}" AND artist:"{}"'.format(title, artist),
        "fmt": "json",
        "limit": 5,
        "inc": "artist-credits+releases",
    }
    mb_search = _get_json(
        conn,
        provider="musicbrainz",
        url=MUSICBRAINZ_RECORDING_URL,
        params=mb_params,
        session=session,
        proxies=proxies,
        headers={"User-Agent": MUSICBRAINZ_USER_AGENT, "Accept": "application/json"},
        interval_seconds=1.05,
    )
    mb_match = _choose_musicbrainz_recording(
        mb_search, metadata,
        str(itunes_track.get("collectionName") or "") if itunes_track else "",
    )

    apple = None
    if itunes_track:
        apple = {
            "artist_id": str(itunes_track.get("artistId") or ""),
            "artist_name": str(itunes_track.get("artistName") or ""),
            "artist_url": str(itunes_track.get("artistViewUrl") or ""),
            "track_id": str(itunes_track.get("trackId") or ""),
            "track_name": str(itunes_track.get("trackName") or ""),
            "track_url": str(itunes_track.get("trackViewUrl") or ""),
            "collection_id": str(itunes_track.get("collectionId") or ""),
            "collection_name": str(itunes_track.get("collectionName") or ""),
            "collection_url": str(itunes_track.get("collectionViewUrl") or ""),
            "artwork_url": str(itunes_track.get("artworkUrl100") or ""),
            "release_date": str(itunes_track.get("releaseDate") or ""),
            "genre": str(itunes_track.get("primaryGenreName") or ""),
            "track_number": int(itunes_track.get("trackNumber") or 0) or None,
            "disc_number": int(itunes_track.get("discNumber") or 0) or None,
            "track_count": int(itunes_track.get("trackCount") or 0) or None,
            "duration_ms": int(itunes_track.get("trackTimeMillis") or 0) or None,
            "isrc": str(itunes_track.get("isrc") or ""),
        }

    musicbrainz = None
    artist_profile = None
    if mb_match:
        recording = mb_match["recording"]
        release = mb_match.get("release") or {}
        credits = _musicbrainz_artist_names(recording.get("artist-credit"))
        matched_artist_credit = _choose_musicbrainz_artist_credit(
            recording.get("artist-credit"), artist
        )
        if matched_artist_credit:
            artist_profile = _musicbrainz_artist_profile(
                conn, matched_artist_credit, session=session, proxies=proxies
            )
        musicbrainz = {
            "recording_id": str(recording.get("id") or ""),
            "recording_url": (
                "https://musicbrainz.org/recording/{}".format(recording.get("id"))
                if recording.get("id") else ""
            ),
            "artist_name": artist,
            "artist_id": str((matched_artist_credit or {}).get("id") or ""),
            "artist_url": (
                "https://musicbrainz.org/artist/{}".format(matched_artist_credit.get("id"))
                if matched_artist_credit else ""
            ),
            "release_id": str(release.get("id") or ""),
            "release_title": str(release.get("title") or ""),
            "release_url": (
                "https://musicbrainz.org/release/{}".format(release.get("id"))
                if release.get("id") else ""
            ),
            "first_release_date": str(
                release.get("date") or recording.get("first-release-date") or ""
            ),
            "artist_credit": credits,
            "artist_profile": artist_profile,
        }

    artist_profile_verified = bool(
        apple and artist_profile
        and apple.get("artist_id")
        and _normalized(apple.get("artist_name")) == _normalized(artist)
        and _normalized(artist_profile.get("name")) == _normalized(artist)
    )

    confirmed = bool(
        apple and musicbrainz and musicbrainz.get("release_id")
        and _normalized(apple.get("collection_name"))
        == _normalized(musicbrainz.get("release_title"))
    )

    album_tracks = []
    if confirmed and apple and apple.get("collection_id"):
        lookup = _get_json(
            conn,
            provider="apple_itunes",
            url=ITUNES_LOOKUP_URL,
            params={
                "id": apple["collection_id"],
                "entity": "song",
                "limit": 200,
                "country": search_params["country"],
            },
            session=session,
            proxies=proxies,
            headers={"User-Agent": "FXMusicPlayer/0.1"},
            interval_seconds=3.1,
        )
        for item in lookup.get("results", []) if isinstance(lookup.get("results"), list) else []:
            if not isinstance(item, dict) or item.get("wrapperType") != "track":
                continue
            track_title = str(item.get("trackName") or "").strip()
            if not track_title:
                continue
            album_tracks.append({
                "title": track_title[:300],
                "artist": str(item.get("artistName") or apple["artist_name"])[:300],
                "track_number": int(item.get("trackNumber") or 0) or None,
                "disc_number": int(item.get("discNumber") or 0) or 1,
                "duration_ms": int(item.get("trackTimeMillis") or 0) or None,
                "apple_track_id": str(item.get("trackId") or ""),
                "apple_track_url": str(item.get("trackViewUrl") or ""),
            })
            if len(album_tracks) >= 250:
                break

    enrichment = {
        "status": "confirmed" if confirmed else ("suggested" if apple or musicbrainz else "not_found"),
        "provider_verified": bool(confirmed and album_tracks),
        "artist_profile_verified": artist_profile_verified,
        "artist_profile": artist_profile if artist_profile_verified else None,
        "apple": apple,
        "musicbrainz": musicbrainz,
        "album_tracks": album_tracks if confirmed else [],
    }

    merged = dict(metadata)
    if apple:
        if not merged.get("artist"):
            merged["artist"] = apple["artist_name"]
        if not merged.get("album_artist"):
            merged["album_artist"] = apple["artist_name"]
        if not merged.get("album"):
            merged["album"] = apple["collection_name"]
        if not merged.get("year") and apple.get("release_date"):
            merged["year"] = apple["release_date"][:4]
            merged["date"] = merged.get("date") or apple["release_date"]
        if not merged.get("genre") and apple.get("genre"):
            merged["genre"] = apple["genre"]
        if not merged.get("track_number") and apple.get("track_number"):
            merged["track_number"] = apple["track_number"]
        if not merged.get("disc_number") and apple.get("disc_number"):
            merged["disc_number"] = apple["disc_number"]

    merged["provider_enrichment"] = enrichment
    return merged
