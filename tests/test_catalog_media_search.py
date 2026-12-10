"""Tests for admin search over Telegram intake audio and catalog metadata."""
import sqlite3
import unittest

from backend.catalog_media_search import search_incoming_audio_rows


class CatalogMediaSearchTests(unittest.TestCase):
    def setUp(self):
        self.legacy = sqlite3.connect(":memory:")
        self.legacy.row_factory = sqlite3.Row
        self.catalog = sqlite3.connect(":memory:")
        self.catalog.row_factory = sqlite3.Row

        self.legacy.execute(
            """CREATE TABLE tg_media (
                id INTEGER PRIMARY KEY,
                user_id TEXT,
                media_type TEXT,
                title TEXT,
                artist TEXT,
                cover_url TEXT,
                thumb_file_id TEXT,
                thumb_file_path TEXT,
                cover_source TEXT,
                created_at TEXT,
                file_unique_id TEXT,
                file_name TEXT,
                mime_type TEXT,
                duration_seconds INTEGER,
                file_size_bytes INTEGER,
                source_chat_id TEXT,
                source_chat_type TEXT,
                source_chat_title TEXT,
                source_message_id TEXT,
                source_user_id TEXT,
                source_username TEXT,
                source_display_name TEXT
            )"""
        )
        self.catalog.executescript(
            """
            CREATE TABLE artists (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY,
                public_id TEXT,
                title TEXT,
                duration_ms INTEGER,
                updated_at TEXT
            );
            CREATE TABLE track_artists (
                track_id INTEGER,
                artist_id INTEGER,
                role TEXT,
                position INTEGER
            );
            CREATE TABLE audio_sources (
                id INTEGER PRIMARY KEY,
                track_id INTEGER,
                source_type TEXT,
                provider TEXT,
                external_source_id TEXT,
                rights_status TEXT,
                availability_status TEXT
            );
            CREATE TABLE artwork_assets (id INTEGER PRIMARY KEY, source_url TEXT);
            CREATE TABLE track_artworks (
                track_id INTEGER,
                artwork_id INTEGER,
                is_primary INTEGER,
                position INTEGER
            );
            """
        )
        self.legacy.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,created_at,file_name,source_chat_title,source_user_id)
               VALUES (1,'111','tg_audio','Raw telegram filename','Unknown','2026-12-10',
                       'demo_upload.mp3','My Channel','777')"""
        )
        self.legacy.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,created_at,file_name)
               VALUES (2,'222','tg_audio','Another raw title','Guest Artist','2026-12-10',
                       'other.mp3')"""
        )
        self.legacy.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,created_at)
               VALUES (3,'111','tg_video','Video result','Guest Artist','2026-12-10')"""
        )
        self.legacy.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,created_at)
               VALUES (4,'111','tg_audio','Тестовая мелодия','Исполнитель','2026-12-10')"""
        )
        self._create_catalog_track(
            track_id=10, public_id="public-a", title="Canonical album track",
            media_ref="fx-tg-media:1", provider="FX Personal Media",
            artist="Canonical Artist", rights="personal",
        )
        self._create_catalog_track(
            track_id=11, public_id="public-b", title="Licensed catalog result",
            media_ref="fx-tg-media:2", provider="FX Personal Media",
            artist="Licensed Artist", rights="licensed",
        )

    def tearDown(self):
        self.legacy.close()
        self.catalog.close()

    def _create_catalog_track(self, *, track_id, public_id, title, media_ref,
                              provider, artist, rights):
        self.catalog.execute("INSERT INTO artists(id,name) VALUES (?,?)",
                             (track_id, artist))
        self.catalog.execute(
            "INSERT INTO tracks(id,public_id,title,duration_ms,updated_at) VALUES (?,?,?,?,?)",
            (track_id, public_id, title, 123000, "2026-12-10T00:00:00Z"),
        )
        self.catalog.execute(
            "INSERT INTO track_artists(track_id,artist_id,role,position) VALUES (?,?,?,?)",
            (track_id, track_id, "primary", 0),
        )
        self.catalog.execute(
            """INSERT INTO audio_sources
               (track_id,source_type,provider,external_source_id,rights_status,availability_status)
               VALUES (?,'telegram',?,?,?,'available')""",
            (track_id, provider, media_ref, rights),
        )

    def search(self, query):
        return search_incoming_audio_rows(self.legacy, self.catalog, query, limit=60)

    def test_searches_unlinked_intake_metadata_and_source_chat(self):
        by_title = self.search("raw telegram")
        self.assertEqual([item["id"] for item in by_title], [1])
        by_chat = self.search("my channel")
        self.assertEqual([item["id"] for item in by_chat], [1])
        by_sender = self.search("777")
        self.assertEqual([item["id"] for item in by_sender], [1])

    def test_searches_canonical_title_and_attaches_metadata_to_original_media_row(self):
        results = self.search("canonical album")
        self.assertEqual([item["id"] for item in results], [1])
        self.assertEqual(results[0]["catalog"]["public_id"], "public-a")
        self.assertEqual(results[0]["catalog"]["artist_names"], "Canonical Artist")

    def test_licensed_sources_are_not_added_to_personal_intake_search(self):
        self.assertEqual(self.search("licensed catalog"), [])

    def test_only_audio_intake_rows_are_returned(self):
        self.assertEqual(self.search("video result"), [])

    def test_short_queries_return_no_results(self):
        self.assertEqual(self.search("x"), [])

    def test_russian_search_is_case_insensitive(self):
        self.assertEqual([item["id"] for item in self.search("ТЕСТОВАЯ")], [4])
        self.assertEqual([item["id"] for item in self.search("тестовая")], [4])


if __name__ == "__main__":
    unittest.main()
