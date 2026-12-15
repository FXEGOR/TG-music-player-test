"""Tests for global Telegram intake ownership and duplicate detection."""
import sqlite3
import unittest

from backend.telegram_intake import (
    find_user_media_duplicate,
    normalize_media_label,
    resolve_media_duration,
    telegram_reply_targets,
)


class TelegramMediaDuplicateTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """CREATE TABLE tg_media (
                id INTEGER PRIMARY KEY,
                user_id TEXT,
                media_type TEXT,
                title TEXT,
                artist TEXT,
                file_id TEXT,
                file_unique_id TEXT,
                duration_seconds INTEGER,
                file_size_bytes INTEGER
            )"""
        )
        self.conn.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,file_id,file_unique_id,duration_seconds,file_size_bytes)
               VALUES (1,'111','tg_audio','Northern Lights.mp3','Nova','file-a','unique-a',212,5432100)"""
        )

    def tearDown(self):
        self.conn.close()

    def find(self, **overrides):
        args = {
            "user_id": "111",
            "media_type": "tg_audio",
            "file_unique_id": "",
            "file_id": "different-file",
            "title": "Another title",
            "artist": "Another artist",
            "duration_seconds": 200,
            "file_size_bytes": 1000,
        }
        args.update(overrides)
        return find_user_media_duplicate(self.conn, **args)

    def test_file_unique_id_is_exact_duplicate_for_same_user(self):
        match = self.find(file_unique_id="unique-a", title="Different title")
        self.assertEqual(match["match_type"], "exact")
        self.assertEqual(match["reason"], "file_unique_id")
        self.assertEqual(match["media_id"], 1)

    def test_duplicate_is_scoped_to_the_owner(self):
        self.assertIsNone(self.find(user_id="222", file_unique_id="unique-a"))

    def test_file_id_is_exact_fallback(self):
        match = self.find(file_id="file-a")
        self.assertEqual(match["reason"], "file_id")

    def test_same_metadata_and_size_is_exact_duplicate(self):
        match = self.find(
            title="  NORTHERN-LIGHTS.MP3 ",
            artist="Nova",
            duration_seconds=212,
            file_size_bytes=5432100,
        )
        self.assertEqual(match["match_type"], "exact")
        self.assertEqual(match["reason"], "title_artist_duration_size")

    def test_same_title_artist_duration_but_different_size_is_only_possible(self):
        match = self.find(
            title="Northern Lights",
            artist="Nova",
            duration_seconds=212,
            file_size_bytes=7000000,
        )
        self.assertEqual(match["match_type"], "possible")

    def test_different_duration_is_not_marked_as_duplicate(self):
        self.assertIsNone(
            self.find(
                title="Northern Lights",
                artist="Nova",
                duration_seconds=213,
                file_size_bytes=5432100,
            )
        )

    def test_generic_artist_can_use_same_size_as_additional_signal(self):
        self.conn.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,file_id,file_unique_id,duration_seconds,file_size_bytes)
               VALUES (2,'111','tg_audio','Unknown Track','Telegram','file-b',NULL,180,4000000)"""
        )
        match = self.find(
            title="Unknown Track",
            artist="Telegram",
            duration_seconds=180,
            file_size_bytes=4000000,
        )
        self.assertEqual(match["media_id"], 2)
        self.assertEqual(match["match_type"], "exact")


class TelegramReplyRoutingTests(unittest.TestCase):
    def test_private_message_goes_to_that_user(self):
        self.assertEqual(
            telegram_reply_targets(chat_type="private", chat_id=123, sender_id=123),
            (123, None),
        )

    def test_group_upload_attempts_direct_message_then_falls_back_to_group(self):
        self.assertEqual(
            telegram_reply_targets(chat_type="supergroup", chat_id=-10055, sender_id=123),
            (123, -10055),
        )

    def test_channel_post_has_no_private_recipient_or_bot_reply(self):
        self.assertEqual(
            telegram_reply_targets(chat_type="channel", chat_id=-10077),
            (None, None),
        )

    def test_generic_group_without_sender_is_not_mistaken_for_a_user(self):
        self.assertEqual(
            telegram_reply_targets(chat_type="group", chat_id=-10055),
            (None, None),
        )


class TelegramMediaNormalizationTests(unittest.TestCase):
    def test_stored_telegram_duration_is_used_when_no_catalog_duration_exists(self):
        self.assertEqual(resolve_media_duration(212), 212)

    def test_catalog_duration_takes_precedence_over_stored_telegram_duration(self):
        self.assertEqual(resolve_media_duration(212, 184500), 184.5)

    def test_catalog_duration_of_zero_is_preserved(self):
        self.assertEqual(resolve_media_duration(212, 0), 0)

    def test_missing_or_invalid_durations_return_none(self):
        self.assertIsNone(resolve_media_duration(None))
        self.assertIsNone(resolve_media_duration("not-a-duration"))
        self.assertIsNone(resolve_media_duration(-1))

    def test_title_normalization(self):
        self.assertEqual(
            normalize_media_label("  NORTHERN-LIGHTS.MP3 "),
            "northern lights",
        )


if __name__ == "__main__":
    unittest.main()
