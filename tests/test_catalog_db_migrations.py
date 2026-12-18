"""Tests for additive catalog schema migrations."""
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.catalog_db import (
    MIGRATIONS,
    SCHEMA_PATH,
    connect_catalog_db,
    initialize_catalog_db,
)


class CatalogDatabaseMigrationTests(unittest.TestCase):
    def test_existing_v1_database_gets_private_visibility_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "catalog-test.db"
            connection = sqlite3.connect(str(db_path))
            schema_text = SCHEMA_PATH.read_text(encoding="utf-8")
            checksum = hashlib.sha256(schema_text.encode("utf-8")).hexdigest()
            connection.executescript(
                "BEGIN IMMEDIATE;\n"
                + schema_text
                + "\nINSERT INTO catalog_schema_migrations(version,name,checksum) "
                  "VALUES (1,'catalog-core-v1','{}');\nCOMMIT;".format(checksum)
            )
            connection.execute(
                "INSERT INTO artists(public_id,name) VALUES ('artist-1','Test Artist')"
            )
            connection.execute(
                "INSERT INTO tracks(public_id,title) VALUES ('track-1','Test Track')"
            )
            connection.execute(
                "INSERT INTO releases(public_id,title) VALUES ('release-1','Test Release')"
            )
            connection.commit()
            connection.close()

            initialize_catalog_db(db_path)
            initialize_catalog_db(db_path)  # Migration application must be idempotent.
            backups_v2 = list(Path(folder).glob("catalog-test.before_migration_v2_*.db"))
            backups_v3 = list(Path(folder).glob("catalog-test.before_migration_v3_*.db"))
            backups_v4 = list(Path(folder).glob("catalog-test.before_migration_v4_*.db"))
            backups_v5 = list(Path(folder).glob("catalog-test.before_migration_v5_*.db"))
            backups_v6 = list(Path(folder).glob("catalog-test.before_migration_v6_*.db"))
            backups_v7 = list(Path(folder).glob("catalog-test.before_migration_v7_*.db"))
            backups_v8 = list(Path(folder).glob("catalog-test.before_migration_v8_*.db"))
            backups_v9 = list(Path(folder).glob("catalog-test.before_migration_v9_*.db"))
            backups_v10 = list(Path(folder).glob("catalog-test.before_migration_v10_*.db"))
            backups_v11 = list(Path(folder).glob("catalog-test.before_migration_v11_*.db"))
            self.assertEqual(len(backups_v2), 1)
            self.assertEqual(len(backups_v3), 1)
            self.assertEqual(len(backups_v4), 1)
            self.assertEqual(len(backups_v5), 1)
            self.assertEqual(len(backups_v6), 1)
            self.assertEqual(len(backups_v7), 1)
            self.assertEqual(len(backups_v8), 1)
            self.assertEqual(len(backups_v9), 1)
            self.assertEqual(len(backups_v10), 1)
            self.assertEqual(len(backups_v11), 1)

            with connect_catalog_db(db_path) as migrated:
                versions = [
                    row["version"] for row in migrated.execute(
                        "SELECT version FROM catalog_schema_migrations ORDER BY version"
                    )
                ]
                self.assertEqual(versions, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
                self.assertIsNotNone(migrated.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='popular_artist_seed_queue'"
                ).fetchone())
                self.assertIn("featured_order", {
                    row["name"] for row in migrated.execute("PRAGMA table_info(artists)")
                })
                self.assertIsNotNone(migrated.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='youtube_featured_channels'"
                ).fetchone())
                self.assertIsNotNone(migrated.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='youtube_recommended_videos'"
                ).fetchone())
                self.assertIsNotNone(migrated.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalog_index_jobs'"
                ).fetchone())
                self.assertIsNotNone(migrated.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalog_index_results'"
                ).fetchone())
                self.assertIsNotNone(migrated.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_media_metadata_overrides'"
                ).fetchone())
                for table in (
                    "catalog_metadata_enrichment_jobs",
                    "catalog_provider_cache",
                    "catalog_provider_request_state",
                    "catalog_indexer_backfill_state",
                    "artist_genres",
                ):
                    self.assertIsNotNone(migrated.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                        (table,),
                    ).fetchone())
                backfill_state = migrated.execute(
                    "SELECT last_media_id, scanned_count, is_complete "
                    "FROM catalog_indexer_backfill_state WHERE id=1"
                ).fetchone()
                self.assertIsNotNone(backfill_state)
                self.assertEqual(backfill_state["last_media_id"], 0)
                self.assertEqual(backfill_state["scanned_count"], 0)
                self.assertEqual(backfill_state["is_complete"], 0)

                for table in ("artists", "tracks", "releases"):
                    value = migrated.execute(
                        "SELECT visibility_status FROM {} WHERE id=1".format(table)
                    ).fetchone()["visibility_status"]
                    self.assertEqual(value, "private")

                with self.assertRaises(sqlite3.IntegrityError):
                    migrated.execute(
                        "UPDATE tracks SET visibility_status='unlisted' WHERE id=1"
                    )

    def test_v5_queues_existing_completed_metadata_results(self):
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "catalog-test.db"
            connection = sqlite3.connect(str(db_path))

            # Build a valid v4 database to model a deployment with an existing
            # first-stage indexer queue before provider enrichment is installed.
            for version, name, schema_path in MIGRATIONS[:4]:
                schema_text = schema_path.read_text(encoding="utf-8")
                checksum = hashlib.sha256(schema_text.encode("utf-8")).hexdigest()
                connection.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + schema_text
                    + "\nINSERT INTO catalog_schema_migrations(version,name,checksum) "
                      "VALUES ({}, '{}', '{}');\nCOMMIT;".format(
                          version, name, checksum
                      )
                )

            connection.execute(
                """INSERT INTO catalog_index_jobs(media_id, status, attempts)
                   VALUES (901, 'completed', 1)"""
            )
            connection.execute(
                """INSERT INTO catalog_index_results
                   (media_id, metadata_json, confidence, entity_build_status)
                   VALUES (901, '{"title":"Track","artist":"Artist"}', 1, 'created')"""
            )
            connection.commit()
            connection.close()

            initialize_catalog_db(db_path)

            with connect_catalog_db(db_path) as migrated:
                queued = migrated.execute(
                    """SELECT status, attempts
                         FROM catalog_metadata_enrichment_jobs
                        WHERE media_id=901"""
                ).fetchone()
                self.assertIsNotNone(queued)
                self.assertEqual(queued["status"], "pending")
                self.assertEqual(queued["attempts"], 0)

    def test_migration_registry_has_immutable_sequential_versions(self):
        self.assertEqual([item[0] for item in MIGRATIONS], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
        self.assertEqual(MIGRATIONS[0][1], "catalog-core-v1")
        self.assertEqual(MIGRATIONS[1][1], "catalog-public-visibility-v2")
        self.assertEqual(MIGRATIONS[2][1], "catalog-audio-indexer-v3")
        self.assertEqual(MIGRATIONS[3][1], "catalog-personal-media-overrides-v4")
        self.assertEqual(MIGRATIONS[4][1], "catalog-provider-metadata-enrichment-v5")
        self.assertEqual(MIGRATIONS[5][1], "catalog-automatic-library-backfill-v6")
        self.assertEqual(MIGRATIONS[6][1], "catalog-provider-verified-artist-metadata-v7")
        self.assertEqual(MIGRATIONS[7][1], "catalog-featured-youtube-mix-channels-v8")
        self.assertEqual(MIGRATIONS[8][1], "catalog-youtube-fx-recommendations-v9")
        self.assertEqual(MIGRATIONS[9][1], "catalog-popular-artists-featured-order-v10")
        self.assertEqual(MIGRATIONS[10][1], "catalog-popular-artists-background-queue-v11")


if __name__ == "__main__":
    unittest.main()
