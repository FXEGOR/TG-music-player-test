import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.import_legacy_tg_media import open_catalog
from scripts.import_legacy_tg_media import (
    EXPECTED_AUDIO,
    EXPECTED_TOTAL,
    EXPECTED_VIDEO,
    apply_plan,
    build_plan,
    get_source_rows,
    open_readonly,
    summarize,
    verify_catalog_schema,
)


class LegacyTelegramImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.legacy_path = self.root / "backups.db"
        self.catalog_path = self.root / "catalog.db"
        self._create_legacy_db()
        self._create_catalog_db()

    def tearDown(self):
        self.temp.cleanup()

    def _create_catalog_db(self):
        conn = sqlite3.connect(self.catalog_path)
        conn.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE catalog_schema_migrations (version INTEGER PRIMARY KEY, checksum TEXT);
            INSERT INTO catalog_schema_migrations VALUES (1, 'test');
            CREATE TABLE artists (
                id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT UNIQUE, name TEXT,
                artist_type TEXT, verification_status TEXT
            );
            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT UNIQUE, title TEXT,
                version_type TEXT, notes TEXT, verification_status TEXT
            );
            CREATE TABLE track_artists (
                track_id INTEGER, artist_id INTEGER, role TEXT, position INTEGER,
                PRIMARY KEY (track_id, artist_id, role),
                FOREIGN KEY(track_id) REFERENCES tracks(id),
                FOREIGN KEY(artist_id) REFERENCES artists(id)
            );
            CREATE TABLE audio_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT UNIQUE, track_id INTEGER,
                source_type TEXT, provider TEXT, external_source_id TEXT, telegram_file_id TEXT,
                availability_status TEXT, rights_status TEXT, rights_note TEXT,
                FOREIGN KEY(track_id) REFERENCES tracks(id)
            );
            CREATE TABLE artwork_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT UNIQUE,
                source_url TEXT, rights_status TEXT
            );
            CREATE TABLE track_artworks (
                track_id INTEGER, artwork_id INTEGER, is_primary INTEGER, manually_set INTEGER,
                PRIMARY KEY(track_id, artwork_id),
                FOREIGN KEY(track_id) REFERENCES tracks(id),
                FOREIGN KEY(artwork_id) REFERENCES artwork_assets(id)
            );
            CREATE TABLE metadata_provenance (
                id INTEGER PRIMARY KEY AUTOINCREMENT, entity_type TEXT, entity_id INTEGER,
                field_name TEXT, source_type TEXT, source_name TEXT,
                confidence REAL, verification_status TEXT
            );
            CREATE TABLE catalog_import_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT, source_name TEXT,
                source_file_name TEXT, status TEXT, total_rows INTEGER,
                notes TEXT, imported_rows INTEGER DEFAULT 0, rejected_rows INTEGER DEFAULT 0,
                completed_at TEXT
            );
            CREATE TABLE catalog_import_rows (
                id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id INTEGER, row_number INTEGER,
                raw_row_json TEXT, status TEXT, target_entity_type TEXT,
                target_entity_id INTEGER, note TEXT,
                UNIQUE(batch_id, row_number),
                FOREIGN KEY(batch_id) REFERENCES catalog_import_batches(id)
            );
        """)
        conn.commit()
        conn.close()

    def _create_legacy_db(self):
        conn = sqlite3.connect(self.legacy_path)
        conn.executescript("""
            CREATE TABLE user_identities (
                provider TEXT, provider_user_id TEXT, user_id TEXT, created_at TEXT
            );
            CREATE TABLE tg_media (
                id INTEGER PRIMARY KEY, user_id TEXT, media_type TEXT,
                title TEXT, artist TEXT, file_id TEXT, cover_url TEXT
            );
        """)
        conn.execute(
            "INSERT INTO user_identities VALUES ('telegram', '123456789', 'tg:123456789', 'now')"
        )
        media_id = 1
        for i in range(EXPECTED_AUDIO):
            conn.execute(
                "INSERT INTO tg_media VALUES (?, '123456789', 'tg_audio', ?, 'Test Artist', ?, NULL)",
                (media_id, f"Track {i}", f"file-id-{i}"),
            )
            media_id += 1
        for i in range(EXPECTED_VIDEO):
            conn.execute(
                "INSERT INTO tg_media VALUES (?, '123456789', 'tg_video', ?, 'Video Artist', ?, NULL)",
                (media_id, f"Video {i}", f"video-id-{i}"),
            )
            media_id += 1
        # A channel/chat group is deliberately present and must never be selected.
        for i in range(342):
            conn.execute(
                "INSERT INTO tg_media VALUES (?, '-100999', 'tg_audio', ?, 'Channel Artist', ?, NULL)",
                (media_id, f"Channel Track {i}", f"channel-file-{i}"),
            )
            media_id += 1
        conn.commit()
        conn.close()

    def test_selects_only_expected_personal_audio_and_excludes_videos_channel(self):
        old = open_readonly(self.legacy_path)
        try:
            rows, counts = get_source_rows(old, "123456789")
        finally:
            old.close()
        self.assertEqual(counts, {"total": EXPECTED_TOTAL, "audio": EXPECTED_AUDIO, "video": EXPECTED_VIDEO})
        self.assertEqual(len(rows), EXPECTED_AUDIO)
        self.assertTrue(all(row["media_type"] == "tg_audio" for row in rows))
        self.assertFalse(any("Channel Track" in row["title"] for row in rows))

    def test_dry_run_plan_does_not_write_and_is_idempotent_after_apply(self):
        old = open_readonly(self.legacy_path)
        try:
            rows, counts = get_source_rows(old, "123456789")
        finally:
            old.close()

        catalog = open_catalog(self.catalog_path, read_only=False)
        try:
            verify_catalog_schema(catalog)
            plan = build_plan(rows, catalog)
            summary = summarize(plan, counts)
            self.assertEqual(summary["new_tracks"], EXPECTED_AUDIO)
            self.assertEqual(summary["new_artists"], 1)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], 0)

            catalog.execute("BEGIN IMMEDIATE")
            result = apply_plan(catalog, plan)
            catalog.commit()
            self.assertEqual(result["imported_sources"], EXPECTED_AUDIO)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], EXPECTED_AUDIO)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM audio_sources").fetchone()[0], EXPECTED_AUDIO)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 1)
            provenance = catalog.execute("SELECT confidence FROM metadata_provenance LIMIT 1").fetchone()
            self.assertIsNone(provenance[0])

            second_plan = build_plan(rows, catalog)
            second_summary = summarize(second_plan, counts)
            self.assertEqual(second_summary["already_imported"], EXPECTED_AUDIO)
            self.assertEqual(second_summary["new_tracks"], 0)
        finally:
            catalog.close()

    def test_same_title_artist_reuses_one_track_but_keeps_distinct_audio_sources(self):
        catalog = open_catalog(self.catalog_path, read_only=False)
        try:
            rows = [
                {"id": 10, "title": "Same Song", "artist": "Same Artist", "file_id": "file-one", "cover_url": None},
                {"id": 11, "title": " same   song ", "artist": "SAME ARTIST", "file_id": "file-two", "cover_url": None},
                {"id": 12, "title": "Same Song", "artist": "Same Artist", "file_id": "file-two", "cover_url": None},
            ]
            plan = build_plan(rows, catalog)
            summary = summarize(plan, {"total": 3, "audio": 3, "video": 0})
            self.assertEqual(summary["new_tracks"], 1)
            self.assertEqual(summary["sources_to_attach"], 2)
            self.assertEqual(summary["duplicate_sources"], 1)
            catalog.execute("BEGIN IMMEDIATE")
            apply_plan(catalog, plan)
            catalog.commit()
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], 1)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM audio_sources").fetchone()[0], 2)
        finally:
            catalog.close()

    def test_placeholder_artist_is_not_created_or_used_to_merge_distinct_files(self):
        catalog = open_catalog(self.catalog_path, read_only=False)
        try:
            rows = [
                {"id": 20, "title": "Uncredited Song", "artist": "Telegram", "file_id": "file-one", "cover_url": None},
                {"id": 21, "title": "Uncredited Song", "artist": "Telegram", "file_id": "file-two", "cover_url": None},
                {"id": 22, "title": "Unknown Song", "artist": "<unknown>", "file_id": "file-three", "cover_url": None},
                {"id": 23, "title": "No Credit", "artist": "", "file_id": "file-four", "cover_url": None},
            ]
            plan = build_plan(rows, catalog)
            summary = summarize(plan, {"total": 4, "audio": 4, "video": 0})
            self.assertEqual(summary["new_tracks"], 4)
            self.assertEqual(summary["new_artists"], 0)
            self.assertEqual(summary["sources_to_attach"], 4)
            self.assertEqual(summary["needs_review"], 0)

            catalog.execute("BEGIN IMMEDIATE")
            apply_plan(catalog, plan)
            catalog.commit()
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], 4)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 0)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM track_artists").fetchone()[0], 0)
            self.assertEqual(catalog.execute("SELECT COUNT(*) FROM audio_sources").fetchone()[0], 4)
            notes = [r[0] for r in catalog.execute("SELECT notes FROM tracks")]
            self.assertTrue(all("did not contain a reliable artist credit" in note for note in notes))
        finally:
            catalog.close()

    def test_wrong_count_or_unregistered_id_is_rejected(self):
        old = open_readonly(self.legacy_path)
        try:
            with self.assertRaises(ValueError):
                get_source_rows(old, "-100999")
            with self.assertRaises(ValueError):
                get_source_rows(old, "987654321")
        finally:
            old.close()


if __name__ == "__main__":
    unittest.main()
