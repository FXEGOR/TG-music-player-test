import sqlite3
import unittest
from pathlib import Path

from backend.catalog_personal_overrides import (
    load_personal_media_overrides,
    normalize_override_text,
    save_personal_media_override,
)


class PersonalMediaOverrideTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        schema_path = Path(__file__).resolve().parents[1] / "database" / "catalog_schema_v4.sql"
        self.conn.executescript(schema_path.read_text(encoding="utf-8"))

    def tearDown(self):
        self.conn.close()

    def test_saves_and_loads_only_for_owner(self):
        active = save_personal_media_override(
            self.conn,
            owner_user_id="user-1",
            media_id=42,
            title_override=" Ne Naprasno ",
            artist_override="Soft Blade",
        )
        self.assertTrue(active)

        own = load_personal_media_overrides(
            self.conn, owner_user_id="user-1", media_ids=[42]
        )
        other = load_personal_media_overrides(
            self.conn, owner_user_id="user-2", media_ids=[42]
        )
        self.assertEqual(own[42]["title_override"], "Ne Naprasno")
        self.assertEqual(own[42]["artist_override"], "Soft Blade")
        self.assertEqual(other, {})

    def test_updates_and_clears_an_override(self):
        save_personal_media_override(
            self.conn, owner_user_id="user-1", media_id=42,
            title_override="Old title", artist_override="Artist",
        )
        save_personal_media_override(
            self.conn, owner_user_id="user-1", media_id=42,
            title_override="New title", artist_override=None,
        )
        value = load_personal_media_overrides(
            self.conn, owner_user_id="user-1", media_ids=[42]
        )[42]
        self.assertEqual(value, {
            "title_override": "New title",
            "artist_override": None,
        })

        active = save_personal_media_override(
            self.conn, owner_user_id="user-1", media_id=42,
            title_override=None, artist_override=None,
        )
        self.assertFalse(active)
        self.assertEqual(
            load_personal_media_overrides(
                self.conn, owner_user_id="user-1", media_ids=[42]
            ),
            {},
        )

    def test_normalizes_and_validates_text(self):
        self.assertEqual(
            normalize_override_text("  Track   Name\n", field="title", max_length=20),
            "Track Name",
        )
        self.assertIsNone(normalize_override_text("   ", field="title", max_length=20))
        with self.assertRaises(ValueError):
            normalize_override_text("x" * 21, field="title", max_length=20)
        with self.assertRaises(ValueError):
            normalize_override_text(123, field="title", max_length=20)


if __name__ == "__main__":
    unittest.main()
