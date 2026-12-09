"""Tests for owner-scoped deletion of Telegram media entries."""
import sqlite3
import unittest

from backend.user_media import delete_personal_tg_media


class PersonalTelegramMediaDeletionTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            """
            CREATE TABLE tg_media (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                media_type TEXT NOT NULL,
                title TEXT NOT NULL,
                artist TEXT NOT NULL,
                file_id TEXT NOT NULL
            )
            """
        )
        self.conn.executemany(
            """INSERT INTO tg_media
               (id, user_id, media_type, title, artist, file_id)
               VALUES (?, ?, 'tg_audio', 'Same title', 'Same artist', ?)""",
            [
                (10, "12345", "file-a"),
                (11, "12345", "file-b"),
                (12, "67890", "file-c"),
            ],
        )

    def tearDown(self):
        self.conn.close()

    def test_deletes_only_the_exact_duplicate_owned_by_the_user(self):
        self.assertTrue(
            delete_personal_tg_media(self.conn, 10, {"12345", "test_12345"})
        )
        rows = self.conn.execute(
            "SELECT id, user_id FROM tg_media ORDER BY id"
        ).fetchall()
        self.assertEqual(rows, [(11, "12345"), (12, "67890")])

    def test_cannot_delete_another_users_media(self):
        self.assertFalse(delete_personal_tg_media(self.conn, 12, {"12345"}))
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM tg_media WHERE id=12").fetchone()[0],
            1,
        )

    def test_missing_ids_and_empty_owner_list_are_safe(self):
        self.assertFalse(delete_personal_tg_media(self.conn, 999, {"12345"}))
        self.assertFalse(delete_personal_tg_media(self.conn, 10, set()))
        self.assertFalse(delete_personal_tg_media(self.conn, 0, {"12345"}))


if __name__ == "__main__":
    unittest.main()
