"""Tests for the provider enrichment worker's isolation from first-stage jobs."""
import json
import tempfile
import unittest
from pathlib import Path

from backend.catalog_db import connect_catalog_db, initialize_catalog_db
from backend.catalog_metadata_queue import enqueue_catalog_metadata_job
from backend.catalog_metadata_worker import process_catalog_metadata_enrichment_batch


class NoNetworkSession:
    def get(self, *args, **kwargs):
        raise AssertionError("Provider request must not run for incomplete metadata")


class CatalogMetadataWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "catalog.db"
        initialize_catalog_db(self.db_path)

    def tearDown(self):
        self.temp.cleanup()

    def test_incomplete_metadata_is_skipped_without_retrying_first_stage(self):
        with connect_catalog_db(self.db_path) as conn:
            conn.execute(
                "INSERT INTO catalog_index_jobs(media_id, status, attempts) VALUES (200, 'completed', 1)"
            )
            conn.execute(
                """INSERT INTO catalog_index_results
                   (media_id, metadata_json, confidence, entity_build_status)
                   VALUES (200, '{}', 0, 'needs_review')"""
            )
            enqueue_catalog_metadata_job(conn, 200)

        result = process_catalog_metadata_enrichment_batch(
            self.db_path, limit=1, session=NoNetworkSession()
        )
        self.assertEqual(result["processed"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["counts"]["skipped"], 1)

        with connect_catalog_db(self.db_path) as conn:
            enrichment = conn.execute(
                """SELECT status, last_error
                     FROM catalog_metadata_enrichment_jobs
                    WHERE media_id=200"""
            ).fetchone()
            first_stage = conn.execute(
                "SELECT status FROM catalog_index_jobs WHERE media_id=200"
            ).fetchone()
            self.assertEqual(enrichment["status"], "skipped")
            self.assertEqual(enrichment["last_error"], "INSUFFICIENT_ARTIST_OR_TITLE")
            self.assertEqual(first_stage["status"], "completed")


if __name__ == "__main__":
    unittest.main()
