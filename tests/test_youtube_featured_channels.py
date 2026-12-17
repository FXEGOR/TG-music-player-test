import sqlite3
import unittest

from backend.youtube_featured_channels import (
    create_featured_channel,
    get_featured_channel,
    list_featured_channels,
    normalize_channel_id,
    update_featured_channel,
)


class YouTubeFeaturedChannelsTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            CREATE TABLE youtube_featured_channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id TEXT NOT NULL UNIQUE,
                custom_title TEXT NOT NULL DEFAULT '',
                editorial_description TEXT NOT NULL DEFAULT '',
                display_order INTEGER NOT NULL DEFAULT 0,
                visibility_status TEXT NOT NULL DEFAULT 'public',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        self.channel_id = "UC" + "a" * 22

    def tearDown(self):
        self.conn.close()

    def test_normalize_channel_id(self):
        self.assertEqual(normalize_channel_id(self.channel_id), self.channel_id)
        self.assertIsNone(normalize_channel_id("not-a-channel"))

    def test_create_and_list_curated_channel(self):
        item = create_featured_channel(
            self.conn,
            channel_id=self.channel_id,
            custom_title="Night Mixes",
            editorial_description="Long ambient mixes",
            display_order=5,
            now="2026-12-17T12:00:00Z",
        )
        self.assertEqual(item["custom_title"], "Night Mixes")
        self.assertEqual(len(list_featured_channels(self.conn)), 1)
        self.assertEqual(get_featured_channel(self.conn, self.channel_id)["editorial_description"],
                         "Long ambient mixes")

    def test_update_editorial_fields_and_hide_channel(self):
        create_featured_channel(self.conn, channel_id=self.channel_id, now="2026-12-17T12:00:00Z")
        item = update_featured_channel(
            self.conn, self.channel_id,
            custom_title="Late Night Mixes",
            editorial_description="Hand-picked long mixes",
            visibility_status="hidden",
            now="2026-12-17T13:00:00Z",
        )
        self.assertEqual(item["custom_title"], "Late Night Mixes")
        self.assertEqual(item["visibility_status"], "hidden")
        self.assertEqual(list_featured_channels(self.conn), [])
        self.assertEqual(len(list_featured_channels(self.conn, include_hidden=True)), 1)

    def test_reject_invalid_channel_id(self):
        with self.assertRaises(ValueError):
            create_featured_channel(self.conn, channel_id="bad", now="2026-12-17T12:00:00Z")


if __name__ == "__main__":
    unittest.main()
