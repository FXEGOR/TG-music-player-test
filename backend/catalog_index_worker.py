"""Scheduled batch worker for the FX Telegram audio metadata queue.

Run with the same virtualenv and environment as the PythonAnywhere web app:
    python -m backend.catalog_index_worker --limit 1

A scheduled invocation processes only a small bounded batch and exits.
"""
from __future__ import annotations

import argparse
import json
from typing import Optional, Sequence


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Process a small FX audio indexing batch")
    parser.add_argument("--limit", type=int, default=1, help="Jobs to process (1-2)")
    args = parser.parse_args(argv)
    limit = max(1, min(int(args.limit), 2))

    # Import the Flask app only after parsing arguments. This reuses the same
    # private_config/environment settings and database paths as the web app.
    from app import app, _setting, process_catalog_index_batch
    from backend.catalog_admin import parse_admin_ids

    admin_ids = sorted(parse_admin_ids(_setting("FX_CATALOG_ADMIN_IDS", "")))
    if not admin_ids:
        print("FX_CATALOG_ADMIN_IDS is not configured; no indexing job was run.")
        return 2

    with app.app_context():
        result = process_catalog_index_batch(admin_ids[0], limit)

    # Keep task logs aggregate-only: no Telegram IDs, file IDs, or tag payloads.
    summary = {
        "processed": int(result.get("processed") or 0),
        "skipped": int(result.get("skipped") or 0),
        "failed": int(result.get("failed") or 0),
        "counts": result.get("counts") or {},
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
