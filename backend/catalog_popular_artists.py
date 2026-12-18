"""Idempotently seed popular, provider-verified artists into the existing FX catalog."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from .catalog_index_builder import (
    _attach_confirmed_artist_profile,
    _find_artist,
    _find_artist_by_musicbrainz_id,
)
from .catalog_indexer import normalize_tag_text
from .catalog_metadata_providers import (
    ITUNES_SEARCH_URL,
    MUSICBRAINZ_ARTIST_URL,
    MUSICBRAINZ_USER_AGENT,
    ProviderUnavailable,
    _get_json,
    _musicbrainz_artist_profile,
    _normalized,
)


SEED_PATH = Path(__file__).resolve().parents[1] / "database" / "popular_artists_seed.json"


def _load_seed_artists() -> List[Dict[str, Any]]:
    payload = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    rows = payload.get("artists") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise RuntimeError("POPULAR_ARTIST_SEED_INVALID")
    result = []
    seen = set()
    for item in rows:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()[:200]
        key = _normalized(name)
        try:
            featured_order = int(item.get("featured_order"))
        except (TypeError, ValueError, OverflowError):
            continue
        if not name or not key or featured_order < 1 or key in seen:
            continue
        seen.add(key)
        result.append({
            "name": name,
            "featured_order": featured_order,
            "source": str(item.get("source") or "")[:80],
        })
    result.sort(key=lambda item: item["featured_order"])
    return result


def _unique_exact_match(
    rows: Any, *, expected_name: str, name_key: str, id_key: str
) -> Tuple[Optional[Dict[str, Any]], str]:
    expected = _normalized(expected_name)
    matches: Dict[str, Dict[str, Any]] = {}
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            external_id = str(row.get(id_key) or "").strip()
            candidate_name = str(row.get(name_key) or "").strip()
            if external_id and candidate_name and _normalized(candidate_name) == expected:
                matches[external_id] = row
    if len(matches) == 1:
        return next(iter(matches.values())), "matched"
    if not matches:
        return None, "not_found"
    return None, "ambiguous"


def _find_musicbrainz_artist(
    conn, name: str, *, session, proxies=None
) -> Tuple[Optional[Dict[str, str]], str]:
    payload = _get_json(
        conn,
        provider="musicbrainz",
        url=MUSICBRAINZ_ARTIST_URL,
        params={"query": 'artist:"{}"'.format(name.replace('"', "")), "fmt": "json", "limit": 20},
        session=session,
        proxies=proxies,
        headers={"User-Agent": MUSICBRAINZ_USER_AGENT, "Accept": "application/json"},
        interval_seconds=1.05,
        cache_ttl_seconds=90 * 24 * 60 * 60,
    )
    match, status = _unique_exact_match(
        payload.get("artists"),
        expected_name=name,
        name_key="name",
        id_key="id",
    )
    if not match:
        return None, status
    return {"id": str(match["id"]), "name": str(match["name"])}, "matched"


def _find_apple_artist(
    conn, name: str, *, session, proxies=None
) -> Tuple[Optional[Dict[str, str]], str]:
    payload = _get_json(
        conn,
        provider="itunes",
        url=ITUNES_SEARCH_URL,
        params={"term": name, "entity": "musicArtist", "limit": 25},
        session=session,
        proxies=proxies,
        headers={"Accept": "application/json"},
        interval_seconds=0.0,
        cache_ttl_seconds=30 * 24 * 60 * 60,
    )
    match, status = _unique_exact_match(
        payload.get("results"),
        expected_name=name,
        name_key="artistName",
        id_key="artistId",
    )
    if not match:
        return None, status
    return {
        "artist_id": str(match["artistId"]),
        "artist_url": str(match.get("artistLinkUrl") or ""),
    }, "matched"


def _confirmed_external_id(conn, artist_id: int, provider: str) -> Optional[str]:
    row = conn.execute(
        """SELECT external_id FROM artist_external_ids
             WHERE artist_id=? AND provider=? AND match_status='confirmed'
             ORDER BY id LIMIT 1""",
        (int(artist_id), provider),
    ).fetchone()
    return str(row["external_id"]) if row else None


def _process_seed_artist(
    conn, seed: Dict[str, Any], *, session, proxies=None
) -> Dict[str, Any]:
    name = seed["name"]
    musicbrainz, mb_status = _find_musicbrainz_artist(
        conn, name, session=session, proxies=proxies
    )
    if not musicbrainz:
        return {"name": name, "status": "skipped", "reason": "musicbrainz_" + mb_status}

    profile = _musicbrainz_artist_profile(
        conn, musicbrainz, session=session, proxies=proxies
    )
    if not profile:
        return {"name": name, "status": "skipped", "reason": "musicbrainz_profile_unavailable"}

    apple, apple_status = _find_apple_artist(
        conn, profile["name"], session=session, proxies=proxies
    )
    if not apple:
        return {"name": name, "status": "skipped", "reason": "apple_" + apple_status}

    conn.execute("SAVEPOINT popular_artist_seed")
    try:
        # Prefer the stable MusicBrainz identity, then reuse one exact existing
        # FX name/alias. Never merge across a conflicting confirmed provider ID.
        artist_id = _find_artist_by_musicbrainz_id(conn, profile["musicbrainz_id"])
        artist_matched = bool(artist_id)
        ambiguous = False
        if not artist_id:
            artist_id, artist_matched, ambiguous = _find_artist(conn, profile["name"])
        if ambiguous or not artist_id:
            conn.execute("ROLLBACK TO popular_artist_seed")
            conn.execute("RELEASE popular_artist_seed")
            return {"name": name, "status": "skipped", "reason": "fx_artist_match_ambiguous"}

        existing_mb = _confirmed_external_id(conn, artist_id, "MusicBrainz")
        existing_apple = _confirmed_external_id(conn, artist_id, "Apple Music")
        if existing_mb and existing_mb != profile["musicbrainz_id"]:
            conn.execute("ROLLBACK TO popular_artist_seed")
            conn.execute("RELEASE popular_artist_seed")
            return {"name": name, "status": "skipped", "reason": "fx_musicbrainz_identity_conflict"}
        if existing_apple and existing_apple != apple["artist_id"]:
            conn.execute("ROLLBACK TO popular_artist_seed")
            conn.execute("RELEASE popular_artist_seed")
            return {"name": name, "status": "skipped", "reason": "fx_apple_identity_conflict"}

        current = conn.execute(
            "SELECT verification_status, visibility_status FROM artists WHERE id=?",
            (int(artist_id),),
        ).fetchone()
        if not current or current["verification_status"] == "rejected":
            conn.execute("ROLLBACK TO popular_artist_seed")
            conn.execute("RELEASE popular_artist_seed")
            return {"name": name, "status": "skipped", "reason": "fx_artist_rejected"}

        already_verified = (
            current["verification_status"] == "verified"
            and current["visibility_status"] == "public"
            and existing_mb == profile["musicbrainz_id"]
            and existing_apple == apple["artist_id"]
        )
        if not already_verified and not _attach_confirmed_artist_profile(
            conn, int(artist_id), profile, apple
        ):
            conn.execute("ROLLBACK TO popular_artist_seed")
            conn.execute("RELEASE popular_artist_seed")
            return {"name": name, "status": "skipped", "reason": "provider_identity_conflict"}

        featured_order = int(seed["featured_order"])
        conn.execute(
            """UPDATE artists
                  SET featured_order=CASE
                      WHEN featured_order IS NULL OR featured_order>? THEN ?
                      ELSE featured_order END
                WHERE id=? AND visibility_status='public' AND verification_status='verified'""",
            (featured_order, featured_order, int(artist_id)),
        )
        artist = conn.execute(
            "SELECT public_id, name FROM artists WHERE id=?",
            (int(artist_id),),
        ).fetchone()
        conn.execute("RELEASE popular_artist_seed")
        return {
            "name": name,
            "canonical_name": str(artist["name"]),
            "public_id": str(artist["public_id"]),
            "featured_order": featured_order,
            "status": "linked" if artist_matched else "created",
        }
    except Exception:
        conn.execute("ROLLBACK TO popular_artist_seed")
        conn.execute("RELEASE popular_artist_seed")
        raise


def seed_popular_artists_batch(
    catalog_conn,
    *,
    offset: int = 0,
    limit: int = 4,
    session=None,
    proxies=None,
) -> Dict[str, Any]:
    """Resolve and seed one small, retryable batch of popular artists."""
    try:
        start = max(0, int(offset))
        batch_size = max(1, min(int(limit), 5))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Некорректный диапазон импорта исполнителей")

    catalog_conn.create_function("fx_casefold", 1, normalize_tag_text)
    seeds = _load_seed_artists()
    batch = seeds[start:start + batch_size]
    owns_session = session is None
    http_session = session or requests.Session()
    counts = {"created": 0, "linked": 0, "skipped": 0, "retry": 0}
    items = []
    try:
        for seed in batch:
            try:
                result = _process_seed_artist(
                    catalog_conn, seed, session=http_session, proxies=proxies
                )
                # Each artist is an independent unit of work. Commit it before
                # moving to the next provider lookup, because _get_json uses
                # BEGIN IMMEDIATE for the shared provider-rate-limit table.
                catalog_conn.commit()
            except (ProviderUnavailable, requests.RequestException) as exc:
                catalog_conn.rollback()
                result = {
                    "name": seed["name"],
                    "status": "retry",
                    "reason": str(exc)[:240] or "provider_unavailable",
                }
            except Exception as exc:
                catalog_conn.rollback()
                result = {
                    "name": seed["name"],
                    "status": "retry",
                    "reason": type(exc).__name__,
                }
            status = result.get("status", "skipped")
            counts[status if status in counts else "skipped"] += 1
            items.append(result)
    finally:
        if owns_session:
            http_session.close()

    return {
        "total": len(seeds),
        "offset": start,
        "next_offset": start + len(batch),
        "created": counts["created"],
        "linked": counts["linked"],
        "skipped": counts["skipped"],
        "retry": counts["retry"],
        "items": items,
    }


def enqueue_popular_artist_seed_jobs(catalog_conn) -> Dict[str, Any]:
    """Add the curated seed manifest to the durable queue without network work."""
    catalog_conn.create_function("fx_casefold", 1, normalize_tag_text)
    seeds = _load_seed_artists()
    queued_now = 0
    for seed in seeds:
        key = _normalized(seed["name"])
        cursor = catalog_conn.execute(
            """INSERT INTO popular_artist_seed_queue
               (seed_key, seed_order, artist_name, source, status, attempts)
               VALUES (?, ?, ?, ?, 'queued', 0)
               ON CONFLICT(seed_key) DO UPDATE SET
                   seed_order=excluded.seed_order,
                   artist_name=excluded.artist_name,
                   source=excluded.source,
                   status=CASE
                       WHEN popular_artist_seed_queue.status='failed' THEN 'queued'
                       ELSE popular_artist_seed_queue.status END,
                   attempts=CASE
                       WHEN popular_artist_seed_queue.status='failed' THEN 0
                       ELSE popular_artist_seed_queue.attempts END,
                   last_error=CASE
                       WHEN popular_artist_seed_queue.status='failed' THEN NULL
                       ELSE popular_artist_seed_queue.last_error END,
                   updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')""",
            (key, seed["featured_order"], seed["name"], seed["source"]),
        )
        queued_now += max(0, cursor.rowcount)
    catalog_conn.commit()
    result = get_popular_artist_seed_queue_status(catalog_conn)
    result["manifest_total"] = len(seeds)
    result["queued_or_reused"] = queued_now
    return result


def get_popular_artist_seed_queue_status(catalog_conn) -> Dict[str, Any]:
    """Return safe aggregate progress for the admin panel."""
    counts = {
        "queued": 0,
        "processing": 0,
        "completed": 0,
        "skipped": 0,
        "retry": 0,
        "failed": 0,
    }
    rows = catalog_conn.execute(
        """SELECT status, COUNT(*) AS amount
             FROM popular_artist_seed_queue
            GROUP BY status"""
    ).fetchall()
    for row in rows:
        status = str(row["status"] or "")
        if status in counts:
            counts[status] = int(row["amount"] or 0)
    total = sum(counts.values())
    done = counts["completed"] + counts["skipped"] + counts["failed"]
    latest_errors = catalog_conn.execute(
        """SELECT artist_name, last_error, status
             FROM popular_artist_seed_queue
            WHERE last_error IS NOT NULL AND TRIM(last_error)<>''
            ORDER BY updated_at DESC, id DESC
            LIMIT 5"""
    ).fetchall()
    return {
        "total": total,
        "done": done,
        "counts": counts,
        "items": [
            {
                "name": str(row["artist_name"] or ""),
                "status": str(row["status"] or ""),
                "error": str(row["last_error"] or "")[:240],
            }
            for row in latest_errors
        ],
    }


def process_popular_artist_seed_queue(
    catalog_conn,
    *,
    limit: int = 1,
    session=None,
    proxies=None,
) -> Dict[str, Any]:
    """Process a small queue slice; each artist is its own committed unit of work."""
    try:
        batch_size = max(1, min(int(limit), 3))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Некорректный лимит обработки очереди")

    catalog_conn.create_function("fx_casefold", 1, normalize_tag_text)
    owns_session = session is None
    http_session = session or requests.Session()
    items = []
    try:
        for _ in range(batch_size):
            catalog_conn.execute("BEGIN IMMEDIATE")
            row = catalog_conn.execute(
                """SELECT id, artist_name, seed_order, source, attempts
                     FROM popular_artist_seed_queue
                    WHERE attempts < 3
                      AND (
                           status='queued'
                           OR (status='retry' AND updated_at < strftime('%Y-%m-%dT%H:%M:%fZ','now','-4 minutes'))
                           OR (status='processing' AND updated_at < strftime('%Y-%m-%dT%H:%M:%fZ','now','-5 minutes'))
                      )
                    ORDER BY seed_order, id
                    LIMIT 1"""
            ).fetchone()
            if not row:
                catalog_conn.commit()
                break

            job_id = int(row["id"])
            attempts = int(row["attempts"] or 0) + 1
            catalog_conn.execute(
                """UPDATE popular_artist_seed_queue
                      SET status='processing', attempts=?,
                          updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now'),
                          last_error=NULL
                    WHERE id=?""",
                (attempts, job_id),
            )
            catalog_conn.commit()

            seed = {
                "name": str(row["artist_name"] or ""),
                "featured_order": int(row["seed_order"] or 0),
                "source": str(row["source"] or ""),
            }
            try:
                result = _process_seed_artist(
                    catalog_conn, seed, session=http_session, proxies=proxies
                )
                catalog_conn.commit()
                result_status = str(result.get("status") or "skipped")
                queue_status = (
                    "completed" if result_status in {"created", "linked"}
                    else "skipped"
                )
                error = str(result.get("reason") or "")[:240] or None
            except (ProviderUnavailable, requests.RequestException) as exc:
                catalog_conn.rollback()
                queue_status = "retry" if attempts < 3 else "failed"
                result = {"name": seed["name"], "status": queue_status}
                error = str(exc)[:240] or "provider_unavailable"
            except Exception as exc:
                catalog_conn.rollback()
                queue_status = "retry" if attempts < 3 else "failed"
                result = {"name": seed["name"], "status": queue_status}
                error = "{}: {}".format(type(exc).__name__, str(exc))[:240]

            catalog_conn.execute(
                """UPDATE popular_artist_seed_queue
                      SET status=?, last_error=?, result_json=?,
                          completed_at=CASE
                              WHEN ? IN ('completed','skipped','failed')
                              THEN strftime('%Y-%m-%dT%H:%M:%fZ','now')
                              ELSE NULL END,
                          updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                    WHERE id=?""",
                (
                    queue_status,
                    error,
                    json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                    queue_status,
                    job_id,
                ),
            )
            catalog_conn.commit()
            items.append({
                "name": seed["name"],
                "status": queue_status,
                "attempt": attempts,
                "error": error,
            })
    finally:
        if owns_session:
            http_session.close()

    status = get_popular_artist_seed_queue_status(catalog_conn)
    return {
        "processed": len(items),
        "items": items,
        **status,
    }
