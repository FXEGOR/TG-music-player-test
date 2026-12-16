"""Tests for the public music discovery feed."""
import sqlite3
import unittest

from backend.discovery_feed import (
    ensure_discovery_feed_schema,
    get_archive_discovery_track,
    ingest_archive_channel_post,
    list_discovery_feed,
)


class DiscoveryFeedTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT, version_label TEXT,
                duration_ms INTEGER, visibility_status TEXT, verification_status TEXT,
                created_at TEXT
            );
            CREATE TABLE audio_sources (
                id INTEGER PRIMARY KEY, track_id INTEGER, source_type TEXT, provider TEXT,
                availability_status TEXT, rights_status TEXT, telegram_file_id TEXT,
                source_url TEXT, mime_type TEXT, created_at TEXT
            );
            CREATE TABLE track_artists (track_id INTEGER, artist_id INTEGER, role TEXT, position INTEGER);
            CREATE TABLE artists (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE track_artworks (track_id INTEGER, artwork_id INTEGER, is_primary INTEGER, position INTEGER);
            CREATE TABLE artwork_assets (id INTEGER PRIMARY KEY, source_url TEXT, rights_status TEXT);
            """
        )
        ensure_discovery_feed_schema(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_ingests_audio_only_from_configured_archive_channel(self):
        message = {
            "message_id": 55,
            "date": 1797420000,
            "chat": {"id": -10012345, "type": "channel", "title": "FX archive"},
            "forward_origin": {
                "type": "channel",
                "chat": {"id": -100999, "title": "Source", "username": "source_channel"},
                "message_id": 77,
            },
            "audio": {
                "file_id": "telegram-file-id",
                "file_unique_id": "unique-audio-id",
                "title": "Test song",
                "performer": "Test artist",
                "duration": 201,
                "mime_type": "audio/mpeg",
                "file_size": 123456,
            },
        }
        self.assertIsNone(ingest_archive_channel_post(self.conn, message, "-100wrong"))
        track_id = ingest_archive_channel_post(self.conn, message, "-10012345")
        self.assertIsNotNone(track_id)
        self.assertIsNone(ingest_archive_channel_post(self.conn, message, "-10012345"))

        rows = list_discovery_feed(self.conn, limit=10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], track_id)
        self.assertEqual(rows[0]["title"], "Test song")
        self.assertEqual(rows[0]["artist"], "Test artist")
        self.assertEqual(rows[0]["source_label"], "Source")
        self.assertEqual(rows[0]["source_url"], "https://t.me/source_channel/77")
        self.assertEqual(get_archive_discovery_track(self.conn, track_id)["telegram_file_id"], "telegram-file-id")

    def test_ignores_non_audio_and_oversized_files(self):
        base = {"message_id": 1, "chat": {"id": -1001, "type": "channel"}}
        self.assertIsNone(ingest_archive_channel_post(self.conn, dict(base, text="hello"), "-1001"))
        oversized = dict(base, audio={"file_id": "big", "file_size": 21 * 1024 * 1024})
        self.assertIsNone(ingest_archive_channel_post(self.conn, oversized, "-1001"))
        document = dict(base, message_id=2, document={
            "file_id": "doc-audio", "file_name": "track.flac", "mime_type": "application/octet-stream"
        })
        self.assertIsNotNone(ingest_archive_channel_post(self.conn, document, "-1001"))

    def test_public_feed_includes_shareable_fx_sources_but_never_personal_sources(self):
        self.conn.execute(
            """INSERT INTO tracks
               (id, public_id, title, version_label, duration_ms, visibility_status,
                verification_status, created_at)
               VALUES (1, 'public-track', 'Shared track', '', 180000, 'public', 'verified', '2026-12-15')"""
        )
        self.conn.execute("INSERT INTO artists(id, name) VALUES (1, 'Shared artist')")
        self.conn.execute(
            "INSERT INTO track_artists(track_id, artist_id, role, position) VALUES (1, 1, 'primary', 0)"
        )
        self.conn.execute(
            """INSERT INTO audio_sources
               (id, track_id, source_type, provider, availability_status, rights_status,
                telegram_file_id, mime_type, created_at)
               VALUES (1, 1, 'telegram', 'FX Personal Media', 'available', 'personal',
                       'private-file-id', 'audio/mpeg', '2026-12-16')"""
        )
        self.conn.execute(
            """INSERT INTO audio_sources
               (id, track_id, source_type, provider, availability_status, rights_status,
                telegram_file_id, mime_type, created_at)
               VALUES (2, 1, 'telegram', 'FX Shared Archive', 'available', 'user_supplied',
                       'shared-file-id', 'audio/mpeg', '2026-12-16')"""
        )
        rows = list_discovery_feed(self.conn, limit=10)
        catalog_rows = [row for row in rows if row.get("source_kind") == "catalog"]
        self.assertEqual(len(catalog_rows), 1)
        self.assertEqual(catalog_rows[0]["id"], "catalog:public-track")
        self.assertEqual(catalog_rows[0]["artist"], "Shared artist")
        self.assertEqual(catalog_rows[0]["telegram_file_id"], "shared-file-id")


if __name__ == "__main__":
    unittest.main()
