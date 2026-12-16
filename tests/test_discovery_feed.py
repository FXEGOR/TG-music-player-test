"""Tests for ingestion into the shared Telegram archive feed."""
import sqlite3
import unittest

from backend.discovery_feed import (
    ensure_discovery_feed_schema,
    get_archive_discovery_track,
    ingest_archive_channel_post,
    list_archive_discovery_tracks,
)


class DiscoveryFeedTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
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

        rows = list_archive_discovery_tracks(self.conn, limit=10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["archive_id"], track_id)
        self.assertEqual(rows[0]["title"], "Test song")
        self.assertEqual(rows[0]["artist_names"], "Test artist")
        self.assertEqual(rows[0]["source_label"], "Source")
        self.assertEqual(rows[0]["source_url"], "https://t.me/source_channel/77")
        self.assertEqual(rows[0]["duration_ms"], 201000)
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


if __name__ == "__main__":
    unittest.main()
