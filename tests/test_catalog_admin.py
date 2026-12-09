"""Tests for inline artist creation and assignment in the catalog track editor API."""
import tempfile
import unittest
from functools import wraps
from pathlib import Path

from flask import Flask, g

from backend.catalog_admin import create_catalog_admin_blueprint
from backend.catalog_db import connect_catalog_db


class CatalogAdminArtistTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "catalog.db"

        def require_user(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                g.telegram_user_id = "123456"
                return view(*args, **kwargs)
            return wrapped

        app = Flask(__name__)
        app.register_blueprint(create_catalog_admin_blueprint(
            require_telegram_user=require_user,
            admin_ids_provider=lambda: ["123456"],
            database_path=self.db_path,
        ))
        app.testing = True
        self.client = app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_track_can_create_and_assign_multiple_artists_inline(self):
        response = self.client.post("/api/catalog/admin/tracks", json={
            "title": "A track",
            "artists": [
                {"name": "Artist One", "role": "primary", "position": 0},
                {"name": "Artist Two", "role": "featured", "position": 1},
            ],
        })
        self.assertEqual(response.status_code, 201)

        detail = self.client.get(
            "/api/catalog/admin/tracks/" + response.get_json()["public_id"]
        ).get_json()["item"]
        self.assertEqual(
            [(artist["name"], artist["role"]) for artist in detail["artists"]],
            [("Artist One", "primary"), ("Artist Two", "featured")],
        )

        with connect_catalog_db(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM track_artists").fetchone()[0], 2)

    def test_inline_artist_entry_reuses_existing_artist_case_insensitively(self):
        first = self.client.post("/api/catalog/admin/tracks", json={
            "title": "First track",
            "artists": [{"name": "Existing Artist"}],
        })
        second = self.client.post("/api/catalog/admin/tracks", json={
            "title": "Second track",
            "artists": [{"name": "existing artist"}],
        })
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)

        with connect_catalog_db(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM track_artists").fetchone()[0], 2)

    def test_placeholder_artist_values_are_not_created_as_real_artists(self):
        response = self.client.post("/api/catalog/admin/tracks", json={
            "title": "Track without a known artist",
            "artists": [{"name": "Telegram"}],
        })
        self.assertEqual(response.status_code, 400)
        with connect_catalog_db(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], 0)

    def test_update_track_can_add_artist_and_clear_all_artists(self):
        created = self.client.post("/api/catalog/admin/tracks", json={
            "title": "Editable track",
            "artists": [{"name": "Original Artist"}],
        })
        public_id = created.get_json()["public_id"]

        updated = self.client.put("/api/catalog/admin/tracks/" + public_id, json={
            "artists": [{"name": "New Primary"}, {"name": "Guest Artist"}],
        })
        self.assertEqual(updated.status_code, 200)
        detail = self.client.get("/api/catalog/admin/tracks/" + public_id).get_json()["item"]
        self.assertEqual(
            [(artist["name"], artist["role"]) for artist in detail["artists"]],
            [("New Primary", "primary"), ("Guest Artist", "featured")],
        )

        cleared = self.client.put("/api/catalog/admin/tracks/" + public_id, json={"artists": []})
        self.assertEqual(cleared.status_code, 200)
        detail = self.client.get("/api/catalog/admin/tracks/" + public_id).get_json()["item"]
        self.assertEqual(detail["artists"], [])


if __name__ == "__main__":
    unittest.main()
