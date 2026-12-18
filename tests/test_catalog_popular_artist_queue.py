"""Tests for the durable popular artist import queue."""
import sqlite3
import unittest
from unittest.mock import patch

from backend.catalog_metadata_providers import ProviderUnavailable
from backend.catalog_popular_artists import (
    enqueue_popular_artist_seed_jobs,
    get_popular_artist_seed_queue_status,
    process_popular_artist_seed_queue,
)


QUEUE_SCHEMA = """
CREATE TABLE popular_artist_seed_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seed_key TEXT NOT NULL UNIQUE,
    seed_order INTEGER NOT NULL,
    artist_name TEXT NOT NULL,
    source TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    result_json TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    completed_at TEXT
);
"""


class PopularArtistQueueTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(QUEUE_SCHEMA)
        self.conn.commit()
        self.seeds = [
            {"name": "Artist One", "featured_order": 1, "source": "test"},
            {"name": "Artist Two", "featured_order": 2, "source": "test"},
        ]

    def tearDown(self):
        self.conn.close()

    def test_enqueue_is_idempotent(self):
        with patch("backend.catalog_popular_artists._load_seed_artists", return_value=self.seeds):
            first = enqueue_popular_artist_seed_jobs(self.conn)
            second = enqueue_popular_artist_seed_jobs(self.conn)

        self.assertEqual(first["total"], 2)
        self.assertEqual(first["counts"]["queued"], 2)
        self.assertEqual(second["total"], 2)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM popular_artist_seed_queue").fetchone()[0],
            2,
        )

    def test_worker_commits_one_artist_and_updates_progress(self):
        with patch("backend.catalog_popular_artists._load_seed_artists", return_value=self.seeds):
            enqueue_popular_artist_seed_jobs(self.conn)

        with patch(
            "backend.catalog_popular_artists._process_seed_artist",
            return_value={"name": "Artist One", "status": "created", "public_id": "artist-1"},
        ) as process:
            result = process_popular_artist_seed_queue(
                self.conn, limit=1, session=object()
            )

        self.assertEqual(result["processed"], 1)
        self.assertEqual(result["counts"]["completed"], 1)
        self.assertEqual(result["counts"]["queued"], 1)
        process.assert_called_once()
        self.assertFalse(self.conn.in_transaction)

    def test_transient_provider_error_is_deferred_for_next_worker_run(self):
        with patch("backend.catalog_popular_artists._load_seed_artists", return_value=self.seeds):
            enqueue_popular_artist_seed_jobs(self.conn)

        with patch(
            "backend.catalog_popular_artists._process_seed_artist",
            side_effect=ProviderUnavailable("music provider timed out"),
        ):
            result = process_popular_artist_seed_queue(
                self.conn, limit=1, session=object()
            )

        self.assertEqual(result["processed"], 1)
        self.assertEqual(result["counts"]["retry"], 1)
        row = self.conn.execute(
            "SELECT status, attempts FROM popular_artist_seed_queue WHERE seed_order=1"
        ).fetchone()
        self.assertEqual(row["status"], "retry")
        self.assertEqual(row["attempts"], 1)

    def test_queue_status_returns_zero_counts_for_empty_queue(self):
        status = get_popular_artist_seed_queue_status(self.conn)
        self.assertEqual(status["total"], 0)
        self.assertEqual(status["done"], 0)
        self.assertEqual(status["counts"]["queued"], 0)


if __name__ == "__main__":
    unittest.main()
