"""Durable queue helpers for extracting metadata from Telegram audio rows.

This module stores only catalog-side job state and metadata snapshots. The
original Telegram media rows/files remain in backups.db and are never changed.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional


MAX_ATTEMPTS = 5


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def enqueue_catalog_media(conn, media_id: int) -> bool:
    """Add an audio media ID once. Returns True only for a newly queued ID."""
    media_id = int(media_id)
    if media_id <= 0:
        return False
    cursor = conn.execute(
        """INSERT OR IGNORE INTO catalog_index_jobs
           (media_id, status, attempts, next_attempt_at, created_at, updated_at)
           VALUES (?, 'pending', 0, ?, ?, ?)""",
        (media_id, _stamp(_now()), _stamp(_now()), _stamp(_now())),
    )
    return cursor.rowcount == 1


def enqueue_catalog_media_page(conn, media_ids) -> Dict[str, int]:
    """Queue a bounded set of positive media IDs without resetting existing jobs."""
    queued = 0
    examined = 0
    for raw_id in media_ids:
        examined += 1
        try:
            if enqueue_catalog_media(conn, int(raw_id)):
                queued += 1
        except (TypeError, ValueError, OverflowError):
            continue
    return {"examined": examined, "queued": queued}


def enqueue_catalog_backfill_batch(
    legacy_conn,
    catalog_conn,
    *,
    cursor: int = 0,
    queue_capacity: int = 20,
    max_page_size: int = 500,
) -> Dict[str, Any]:
    """Fill the first-stage queue from existing Telegram audio without duplicates.

    The cursor is persisted by the caller in catalog_indexer_backfill_state.
    The helper skips rows already present in the queue and adds no more than
    queue_capacity new jobs in one call.
    """
    try:
        next_cursor = max(0, int(cursor))
        capacity = max(0, min(int(queue_capacity), 5000))
        page_cap = max(1, min(int(max_page_size), 500))
    except (TypeError, ValueError, OverflowError):
        next_cursor, capacity, page_cap = 0, 0, 500

    examined = 0
    queued = 0
    complete = False

    while queued < capacity:
        rows = legacy_conn.execute(
            """SELECT id
                 FROM tg_media
                WHERE media_type='tg_audio' AND id>?
                ORDER BY id
                LIMIT ?""",
            (next_cursor, page_cap),
        ).fetchall()

        if not rows:
            complete = True
            break

        media_ids = [int(row["id"]) for row in rows]
        placeholders = ",".join("?" for _ in media_ids)
        existing = {
            int(row["media_id"])
            for row in catalog_conn.execute(
                "SELECT media_id FROM catalog_index_jobs WHERE media_id IN ({})".format(placeholders),
                media_ids,
            ).fetchall()
        }
        missing_ids = [media_id for media_id in media_ids if media_id not in existing]
        remaining_capacity = capacity - queued

        if len(missing_ids) > remaining_capacity:
            selected_ids = missing_ids[:remaining_capacity]
            last_selected = selected_ids[-1]
            next_cursor = last_selected
            examined += media_ids.index(last_selected) + 1
            result = enqueue_catalog_media_page(catalog_conn, selected_ids)
            queued += int(result.get("queued") or 0)
            break

        next_cursor = media_ids[-1]
        examined += len(media_ids)
        if missing_ids:
            result = enqueue_catalog_media_page(catalog_conn, missing_ids)
            queued += int(result.get("queued") or 0)

        # A short page proves that the cursor reached the end of the library.
        if len(media_ids) < page_cap:
            complete = True
            break

    return {
        "examined": examined,
        "queued": queued,
        "next_cursor": next_cursor,
        "complete": complete,
    }


def claim_next_catalog_index_job(conn, *, lease_seconds: int = 180) -> Optional[Dict[str, Any]]:
    """Atomically lease the next due job; safe against overlapping admin requests."""
    now = _now()
    now_text = _stamp(now)
    lease_until = _stamp(now + timedelta(seconds=max(30, min(int(lease_seconds), 900))))
    conn.execute("BEGIN IMMEDIATE")
    row = conn.execute(
        """SELECT media_id, attempts
             FROM catalog_index_jobs
            WHERE (status='pending' AND next_attempt_at<=?)
               OR (status='processing' AND lease_until IS NOT NULL AND lease_until<=?)
            ORDER BY media_id
            LIMIT 1""",
        (now_text, now_text),
    ).fetchone()
    if not row:
        conn.commit()
        return None

    media_id = int(row["media_id"])
    attempts = int(row["attempts"] or 0) + 1
    conn.execute(
        """UPDATE catalog_index_jobs
              SET status='processing', attempts=?, lease_until=?, updated_at=?,
                  last_error=NULL
            WHERE media_id=?""",
        (attempts, lease_until, now_text, media_id),
    )
    conn.commit()
    return {"media_id": media_id, "attempts": attempts, "lease_until": lease_until}


def complete_catalog_index_job(conn, media_id: int, metadata: Dict[str, Any]) -> None:
    """Persist tag metadata and mark a job complete in one transaction."""
    now = _stamp(_now())
    payload = json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    confidence = float(metadata.get("index_confidence") or 0)
    confidence = min(1.0, max(0.0, confidence))
    conn.execute("BEGIN IMMEDIATE")
    conn.execute(
        """INSERT INTO catalog_index_results(media_id, metadata_json, confidence, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(media_id) DO UPDATE SET
               metadata_json=excluded.metadata_json,
               confidence=excluded.confidence,
               updated_at=excluded.updated_at""",
        (int(media_id), payload, confidence, now, now),
    )
    conn.execute(
        """UPDATE catalog_index_jobs
              SET status='completed', lease_until=NULL, last_error=NULL,
                  completed_at=?, updated_at=?
            WHERE media_id=?""",
        (now, now, int(media_id)),
    )
    conn.commit()


def skip_catalog_index_job(conn, media_id: int, reason: str) -> None:
    """Mark unsupported or untagged media as skipped (not a retryable failure)."""
    now = _stamp(_now())
    conn.execute(
        """UPDATE catalog_index_jobs
              SET status='skipped', lease_until=NULL, last_error=?,
                  completed_at=?, updated_at=?
            WHERE media_id=?""",
        (str(reason or "SKIPPED")[:240], now, now, int(media_id)),
    )


def fail_catalog_index_job(conn, media_id: int, attempts: int, reason: str) -> str:
    """Retry transient errors with bounded exponential backoff."""
    now = _now()
    if int(attempts) >= MAX_ATTEMPTS:
        status = "failed"
        next_attempt = now
    else:
        status = "pending"
        delay = min(60 * (2 ** max(0, int(attempts) - 1)), 3600)
        next_attempt = now + timedelta(seconds=delay)
    conn.execute(
        """UPDATE catalog_index_jobs
              SET status=?, next_attempt_at=?, lease_until=NULL, last_error=?, updated_at=?
            WHERE media_id=?""",
        (status, _stamp(next_attempt), str(reason or "INDEX_FAILED")[:240], _stamp(now), int(media_id)),
    )
    return status


def catalog_indexer_status(conn) -> Dict[str, int]:
    """Return bounded aggregate counts; never includes owners or file identifiers."""
    result = {key: 0 for key in ("pending", "processing", "completed", "skipped", "failed", "results")}
    rows = conn.execute(
        "SELECT status, COUNT(*) AS amount FROM catalog_index_jobs GROUP BY status"
    ).fetchall()
    for row in rows:
        result[str(row["status"])] = int(row["amount"])
    result["results"] = int(
        conn.execute("SELECT COUNT(*) FROM catalog_index_results").fetchone()[0]
    )
    return result
