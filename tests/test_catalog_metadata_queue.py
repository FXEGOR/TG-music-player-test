"""Tests for the independent second-stage metadata enrichment queue."""
import tempfile
import unittest
from pathlib import Path

from backend.catalog_db import connect_catalog_db, initialize_catalog_db
from backend.catalog_metadata_queue import (
    catalog_metadata_enrichment_status,
    claim_next_catalog_metadata_job,
    complete_catalog_metadata_job,
    enqueue_catalog_metadata_job,
    fail_catalog_metadata_job,
)


class CatalogMetadataQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "catalog.db"
        initialize_catalog_db(self.db_path)

    def tearDown(self):
        self.temp.cleanup()

    def _add_indexed_media(self, media_id):
        with connect_catalog_db(self.db_path) as conn:
            conn.execute(
                "INSERT INTO catalog_index_jobs(media_id, status, attempts) VALUES (?, 'completed', 1)",
                (media_id,),
            )

    def test_queue_is_idempotent_and_completes_independently(self):
        self._add_indexed_media(100)
        with connect_catalog_db(self.db_path) as conn:
            self.assertTrue(enqueue_catalog_metadata_job(conn, 100))
            self.assertFalse(enqueue_catalog_metadata_job(conn, 100))
            job = claim_next_catalog_metadata_job(conn)
            self.assertEqual(job["media_id"], 100)
            self.assertEqual(job["attempts"], 1)
            complete_catalog_metadata_job(conn, 100)
            self.assertEqual(
                catalog_metadata_enrichment_status(conn)["completed"], 1
            )

    def test_transient_provider_failure_retries_without_changing_primary_job(self):
        self._add_indexed_media(101)
        with connect_catalog_db(self.db_path) as conn:
            enqueue_catalog_metadata_job(conn, 101)
            job = claim_next_catalog_metadata_job(conn)
            self.assertEqual(job["attempts"], 1)
            status = fail_catalog_metadata_job(
                conn, 101, job["attempts"], "PROVIDER_UNAVAILABLE"
            )
            self.assertEqual(status, "pending")
            primary = conn.execute(
                "SELECT status FROM catalog_index_jobs WHERE media_id=101"
            ).fetchone()
            self.assertEqual(primary["status"], "completed")
            pending = conn.execute(
                "SELECT status, attempts FROM catalog_metadata_enrichment_jobs WHERE media_id=101"
            ).fetchone()
            self.assertEqual(pending["status"], "pending")
            self.assertEqual(pending["attempts"], 1)


if __name__ == "__main__":
    unittest.main()
