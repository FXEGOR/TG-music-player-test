"""Second-stage provider metadata enrichment worker."""
from __future__ import annotations

import json
from typing import Dict, Optional

import requests

from backend.catalog_db import connect_catalog_db
from backend.catalog_index_builder import build_catalog_entities_from_metadata
from backend.catalog_metadata_providers import (
    ProviderUnavailable,
    lookup_dual_source_metadata,
)
from backend.catalog_metadata_queue import (
    claim_next_catalog_metadata_job,
    catalog_metadata_enrichment_status,
    complete_catalog_metadata_job,
    fail_catalog_metadata_job,
    skip_catalog_metadata_job,
)


def process_catalog_metadata_enrichment_batch(
    db_path=None,
    *,
    limit: int = 2,
    proxies=None,
    itunes_country: str = "US",
    session=None,
) -> Dict[str, object]:
    """Enrich completed tag snapshots without downloading the user's audio again."""
    try:
        batch_limit = max(1, min(int(limit), 2))
    except (TypeError, ValueError, OverflowError):
        batch_limit = 1

    owns_session = session is None
    http = session or requests.Session()
    processed = 0
    skipped = 0
    failed = 0

    try:
        for _ in range(batch_limit):
            with connect_catalog_db(db_path) as conn:
                job = claim_next_catalog_metadata_job(conn, lease_seconds=180)
            if not job:
                break

            media_id = int(job["media_id"])
            attempts = int(job["attempts"])
            try:
                with connect_catalog_db(db_path) as conn:
                    row = conn.execute(
                        """SELECT metadata_json
                             FROM catalog_index_results
                            WHERE media_id=?""",
                        (media_id,),
                    ).fetchone()
                if not row:
                    with connect_catalog_db(db_path) as conn:
                        skip_catalog_metadata_job(conn, media_id, "INDEX_RESULT_NOT_FOUND")
                    skipped += 1
                    continue

                try:
                    metadata = json.loads(row["metadata_json"])
                except (TypeError, ValueError):
                    metadata = {}
                if not isinstance(metadata, dict):
                    metadata = {}

                if not str(metadata.get("title") or "").strip() or not str(
                    metadata.get("artist") or metadata.get("album_artist") or ""
                ).strip():
                    with connect_catalog_db(db_path) as conn:
                        skip_catalog_metadata_job(conn, media_id, "INSUFFICIENT_ARTIST_OR_TITLE")
                    skipped += 1
                    continue

                with connect_catalog_db(db_path) as conn:
                    enriched = lookup_dual_source_metadata(
                        conn,
                        metadata,
                        session=http,
                        proxies=proxies,
                        itunes_country=itunes_country,
                    )
                    provider_state = (enriched.get("provider_enrichment") or {}).get("status")
                    conn.execute(
                        """UPDATE catalog_index_results
                              SET metadata_json=?, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                            WHERE media_id=?""",
                        (
                            json.dumps(
                                enriched, ensure_ascii=False,
                                separators=(",", ":"), sort_keys=True
                            ),
                            media_id,
                        ),
                    )
                    conn.commit()

                    if provider_state == "not_found":
                        skip_catalog_metadata_job(conn, media_id, "NO_CONFIDENT_PROVIDER_MATCH")
                        skipped += 1
                        continue

                    build_catalog_entities_from_metadata(conn, media_id, enriched)
                    complete_catalog_metadata_job(conn, media_id)

                processed += 1

            except ProviderUnavailable as exc:
                with connect_catalog_db(db_path) as conn:
                    fail_catalog_metadata_job(
                        conn, media_id, attempts, "PROVIDER_UNAVAILABLE:{}".format(type(exc).__name__)
                    )
                failed += 1
            except Exception as exc:
                # A provider-enrichment failure must never revert the completed
                # first-stage audio indexing job.
                with connect_catalog_db(db_path) as conn:
                    fail_catalog_metadata_job(
                        conn, media_id, attempts, "ENRICHMENT_ERROR:{}".format(type(exc).__name__)
                    )
                failed += 1
    finally:
        if owns_session:
            http.close()

    with connect_catalog_db(db_path) as conn:
        counts = catalog_metadata_enrichment_status(conn)
    return {
        "processed": processed,
        "skipped": skipped,
        "failed": failed,
        "counts": counts,
    }
