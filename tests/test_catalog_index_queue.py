import json
import sqlite3
import unittest

from backend.catalog_index_queue import (
    catalog_indexer_status,
    claim_next_catalog_index_job,
    complete_catalog_index_job,
    enqueue_catalog_media,
    enqueue_catalog_media_page,
    enqueue_catalog_backfill_batch,
    fail_catalog_index_job,
    skip_catalog_index_job,
)


class CatalogIndexQueueTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            CREATE TABLE catalog_index_jobs (
                media_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT NOT NULL,
                lease_until TEXT,
                last_error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE TABLE catalog_index_results (
                media_id INTEGER PRIMARY KEY,
                metadata_json TEXT NOT NULL,
                confidence REAL NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

    def tearDown(self):
        self.conn.close()

    def test_enqueue_is_idempotent_and_page_is_bounded_by_input(self):
        self.assertTrue(enqueue_catalog_media(self.conn, 10))
        self.assertFalse(enqueue_catalog_media(self.conn, 10))
        self.conn.commit()
        result = enqueue_catalog_media_page(self.conn, [11, 12, 0, None, "bad"])
        self.assertEqual(result, {"examined": 5, "queued": 2})
        self.assertEqual(catalog_indexer_status(self.conn)["pending"], 3)

    def test_automatic_backfill_advances_cursor_and_skips_existing_jobs(self):
        legacy = sqlite3.connect(":memory:")
        legacy.row_factory = sqlite3.Row
        legacy.execute(
            "CREATE TABLE tg_media (id INTEGER PRIMARY KEY, media_type TEXT NOT NULL)"
        )
        legacy.executemany(
            "INSERT INTO tg_media(id, media_type) VALUES (?, ?)",
            [
                (1, "tg_audio"),
                (2, "tg_audio"),
                (3, "tg_audio"),
                (4, "tg_video"),
                (5, "tg_audio"),
            ],
        )
        enqueue_catalog_media(self.conn, 2)
        self.conn.commit()

        first = enqueue_catalog_backfill_batch(
            legacy, self.conn, cursor=0, queue_capacity=2
        )
        self.assertEqual(first["queued"], 2)
        self.assertEqual(first["next_cursor"], 3)
        self.assertFalse(first["complete"])
        self.assertEqual(catalog_indexer_status(self.conn)["pending"], 3)

        second = enqueue_catalog_backfill_batch(
            legacy, self.conn, cursor=first["next_cursor"], queue_capacity=2
        )
        self.assertEqual(second["queued"], 1)
        self.assertEqual(second["next_cursor"], 5)
        self.assertTrue(second["complete"])
        self.assertEqual(catalog_indexer_status(self.conn)["pending"], 4)

        legacy.close()

    def test_claim_complete_and_store_metadata_without_owner_fields(self):
        enqueue_catalog_media(self.conn, 25)
        self.conn.commit()
        job = claim_next_catalog_index_job(self.conn)
        self.assertEqual(job["media_id"], 25)
        metadata = {"title": "Track", "artist": "Artist", "index_confidence": 0.75}
        complete_catalog_index_job(self.conn, 25, metadata)
        saved = self.conn.execute(
            "SELECT metadata_json FROM catalog_index_results WHERE media_id=25"
        ).fetchone()
        self.assertEqual(json.loads(saved["metadata_json"]), metadata)
        self.assertEqual(catalog_indexer_status(self.conn)["completed"], 1)
        self.assertEqual(catalog_indexer_status(self.conn)["results"], 1)

    def test_failure_is_retried_and_untagged_file_can_be_skipped(self):
        enqueue_catalog_media(self.conn, 30)
        self.conn.commit()
        job = claim_next_catalog_index_job(self.conn)
        status = fail_catalog_index_job(self.conn, 30, job["attempts"], "PROXY_ERROR")
        self.assertEqual(status, "pending")
        enqueue_catalog_media(self.conn, 31)
        self.conn.commit()
        # 30 has a delayed next_attempt; the next due item is 31.
        next_job = claim_next_catalog_index_job(self.conn)
        self.assertEqual(next_job["media_id"], 31)
        skip_catalog_index_job(self.conn, 31, "NO_TAGS")
        self.conn.commit()
        self.assertEqual(catalog_indexer_status(self.conn)["skipped"], 1)
        self.assertEqual(catalog_indexer_status(self.conn)["pending"], 1)


if __name__ == "__main__":
    unittest.main()
