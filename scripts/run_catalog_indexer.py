#!/usr/bin/env python3
"""Run a bounded FX audio-tag indexing batch on PythonAnywhere.

Example:
  python scripts/run_catalog_indexer.py --enqueue-existing --limit 5

Schedule this command periodically. The backlog scan is idempotent and only
queues tg_audio rows which do not yet have an FX Personal Media catalog source
or an index job. Each invocation downloads at most --limit Telegram files.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import (  # noqa: E402
    CATALOG_DB_PATH,
    DB_PATH,
    _download_personal_audio_for_artwork,
    _setting,
    parse_admin_ids,
)
from backend.catalog_db import connect_catalog_db  # noqa: E402
from backend.catalog_indexer import (  # noqa: E402
    enqueue_unindexed_media,
    get_indexer_status,
    process_index_batch,
)
import sqlite3  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Index audio tags into the FX shared catalog.")
    parser.add_argument("--enqueue-existing", action="store_true",
                        help="queue a bounded batch of old Telegram audio rows before processing")
    parser.add_argument("--enqueue-limit", type=int, default=250,
                        help="maximum old media rows to enqueue per invocation (1-2000)")
    parser.add_argument("--limit", type=int, default=3,
                        help="maximum Telegram files to download and index per invocation (1-20)")
    args = parser.parse_args()

    admin_ids = sorted(parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", "")))
    if not admin_ids:
        print("FX_CATALOG_ADMIN_IDS is empty; cannot download media for indexing.", file=sys.stderr)
        return 2
    indexer_admin_id = admin_ids[0]

    legacy_conn = sqlite3.connect(str(DB_PATH), timeout=30)
    legacy_conn.row_factory = sqlite3.Row
    legacy_conn.execute("PRAGMA busy_timeout = 30000")
    try:
        with connect_catalog_db(CATALOG_DB_PATH) as catalog_conn:
            enqueued = 0
            if args.enqueue_existing:
                enqueued = enqueue_unindexed_media(
                    catalog_conn, legacy_conn, limit=args.enqueue_limit
                )

            def download_audio(media_id: int, owner_user_id: str):
                # The signed-in catalog administrator is authorized to process
                # all incoming Telegram rows; the owner remains on the source row.
                return _download_personal_audio_for_artwork(media_id, indexer_admin_id)

            processed = process_index_batch(
                catalog_conn, legacy_conn, download_audio, limit=args.limit
            )
            status = get_indexer_status(catalog_conn)

        print(json.dumps({
            "enqueued": enqueued,
            "batch": processed,
            "queue": status,
        }, ensure_ascii=False))
        return 0
    finally:
        legacy_conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
