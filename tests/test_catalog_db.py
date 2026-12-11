"""Tests for the isolated FX catalog SQLite initializer."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.catalog_db import connect_catalog_db, initialize_catalog_db


class CatalogDatabaseTests(unittest.TestCase):
    def test_initializes_separate_database_and_records_schema_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "catalog.db"
            result = initialize_catalog_db(db_path)
            self.assertEqual(result, db_path.resolve())
            self.assertTrue(db_path.is_file())

            with connect_catalog_db(db_path) as connection:
                self.assertEqual(
                    connection.execute("PRAGMA foreign_keys").fetchone()[0], 1
                )
                self.assertIsNotNone(
                    connection.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tracks'"
                    ).fetchone()
                )
                migration = connection.execute(
                    "SELECT version, name, checksum FROM catalog_schema_migrations ORDER BY version DESC LIMIT 1"
                ).fetchone()
                self.assertEqual(migration["version"], 3)
                self.assertEqual(migration["name"], "catalog-audio-tag-indexer-v3")
                self.assertTrue(migration["checksum"])

    def test_initializer_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "catalog.db"
            initialize_catalog_db(db_path)
            initialize_catalog_db(db_path)

            with connect_catalog_db(db_path) as connection:
                count = connection.execute(
                    "SELECT COUNT(*) FROM catalog_schema_migrations WHERE version=1"
                ).fetchone()[0]
                self.assertEqual(count, 1)

    def test_refuses_to_open_backup_database_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            backup_path = Path(tmp) / "backups.db"
            with self.assertRaises(ValueError):
                connect_catalog_db(backup_path)

    def test_foreign_keys_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "catalog.db"
            initialize_catalog_db(db_path)

            with connect_catalog_db(db_path) as connection:
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute(
                        """
                        INSERT INTO audio_sources(public_id, track_id, source_type)
                        VALUES ('orphan-audio', 999999, 'telegram')
                        """
                    )


if __name__ == "__main__":
    unittest.main()
