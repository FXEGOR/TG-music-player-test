"""Scheduled GitHub Actions worker for the durable FX popular-artist queue."""
from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Dict

import requests


DEFAULT_APP_URL = "https://cute1world.pythonanywhere.com"
WORKER_PATH = "/api/internal/catalog/popular-artists/process"


def process_queue(*, base_url: str, token: str, limit: int, session=None) -> int:
    if not token:
        raise RuntimeError("FX_INDEXER_WORKER_TOKEN is not configured")

    owns_session = session is None
    http = session or requests.Session()
    url = base_url.rstrip("/") + WORKER_PATH
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    processed_total = 0

    try:
        for index in range(max(1, min(int(limit), 5))):
            response = http.post(
                url,
                headers=headers,
                json={"limit": 1},
                timeout=(5, 180),
            )
            try:
                response.raise_for_status()
                payload: Dict[str, Any] = response.json()
            except Exception as exc:
                raise RuntimeError(
                    "Popular artist worker endpoint returned an invalid response "
                    "(HTTP {}).".format(response.status_code)
                ) from exc
            finally:
                response.close()

            if not isinstance(payload, dict) or payload.get("status") != "ok":
                raise RuntimeError("Popular artist worker returned an unexpected payload")

            items = payload.get("items") if isinstance(payload.get("items"), list) else []
            processed = int(payload.get("processed") or 0)
            if processed <= 0 or not items:
                print("Popular artist queue is empty.")
                break

            processed_total += processed
            for item in items:
                name = str(item.get("name") or "Unknown artist")
                status = str(item.get("status") or "unknown")
                attempt = int(item.get("attempt") or 1)
                print(
                    "Artist {}/{}: {} — {} (attempt {})".format(
                        index + 1, limit, name[:100], status, attempt
                    )
                )

        print("Popular artist worker processed {} queue item(s).".format(processed_total))
        return processed_total
    finally:
        if owns_session:
            http.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=3, help="Maximum artists to process")
    args = parser.parse_args()

    try:
        processed = process_queue(
            base_url=(os.environ.get("FX_APP_BASE_URL", "").strip() or DEFAULT_APP_URL),
            token=os.environ.get("FX_INDEXER_WORKER_TOKEN", "").strip(),
            limit=args.limit,
        )
        return 0 if processed >= 0 else 1
    except Exception as exc:
        print("Popular artist worker failed: {}".format(type(exc).__name__), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
