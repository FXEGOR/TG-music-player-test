"""Durable second-stage queue for external music metadata enrichment."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, Optional


MAX_ATTEMPTS = 5


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def enqueue_catalog_metadata_job(conn, media_id: int) -> bool:
    """Enqueue metadata enrichment after a personal audio file has been indexed."""
    media_id = int(media_id)
    if media_id <= 0:
        return False
    cursor = conn.execute(
        """INSERT OR IGNORE INTO catalog_metadata_enrichment_jobs
           (media_id, status, attempts, next_attempt_at)
           VALUES (?, 'pending', 0, ?)""",
        (media_id, _stamp(_now())),
    )
    conn.commit()
    return cursor.rowcount > 0


def claim_next_catalog_metadata_job(
    conn, *, lease_seconds: int = 180
) -> Optional[Dict[str, object]]:
    """Atomically lease the next due provider-enrichment job."""
    now = _now()
    now_text = _stamp(now)
    lease_until = _stamp(now + timedelta(seconds=max(30, min(int(lease_seconds), 900))))
    conn.execute("BEGIN IMMEDIATE")
    row = conn.execute(
        """SELECT media_id, attempts
             FROM catalog_metadata_enrichment_jobs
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
        """UPDATE catalog_metadata_enrichment_jobs
              SET status='processing', attempts=?, lease_until=?, updated_at=?,
                  last_error=NULL
            WHERE media_id=?""",
        (attempts, lease_until, now_text, media_id),
    )
    conn.commit()
    return {"media_id": media_id, "attempts": attempts, "lease_until": lease_until}


def complete_catalog_metadata_job(conn, media_id: int) -> None:
    now = _stamp(_now())
    conn.execute(
        """UPDATE catalog_metadata_enrichment_jobs
              SET status='completed', lease_until=NULL, last_error=NULL,
                  completed_at=?, updated_at=?
            WHERE media_id=?""",
        (now, now, int(media_id)),
    )
    conn.commit()


def skip_catalog_metadata_job(conn, media_id: int, reason: str) -> None:
    now = _stamp(_now())
    conn.execute(
        """UPDATE catalog_metadata_enrichment_jobs
              SET status='skipped', lease_until=NULL, last_error=?,
                  completed_at=?, updated_at=?
            WHERE media_id=?""",
        (str(reason or "NO_PROVIDER_MATCH")[:240], now, now, int(media_id)),
    )
    conn.commit()


def fail_catalog_metadata_job(
    conn, media_id: int, attempts: int, reason: str
) -> str:
    """Retry transient provider failures with bounded exponential backoff."""
    now = _now()
    if int(attempts) >= MAX_ATTEMPTS:
        status = "failed"
        next_attempt = now
    else:
        status = "pending"
        delay = min(60 * (2 ** max(0, int(attempts) - 1)), 3600)
        next_attempt = now + timedelta(seconds=delay)
    conn.execute(
        """UPDATE catalog_metadata_enrichment_jobs
              SET status=?, next_attempt_at=?, lease_until=NULL,
                  last_error=?, updated_at=?
            WHERE media_id=?""",
        (status, _stamp(next_attempt), str(reason or "PROVIDER_UNAVAILABLE")[:240],
         _stamp(now), int(media_id)),
    )
    conn.commit()
    return status


def catalog_metadata_enrichment_status(conn) -> Dict[str, int]:
    counts = {
        key: 0 for key in ("pending", "processing", "completed", "skipped", "failed")
    }
    rows = conn.execute(
        """SELECT status, COUNT(*) AS amount
             FROM catalog_metadata_enrichment_jobs
            GROUP BY status"""
    ).fetchall()
    for row in rows:
        counts[str(row["status"])] = int(row["amount"])
    return counts
