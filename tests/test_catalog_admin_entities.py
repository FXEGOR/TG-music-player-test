"""End-to-end admin write and public read test for FX artist/release cards."""
import tempfile
import unittest
from functools import wraps
from pathlib import Path

from flask import Flask, g

from backend.catalog_admin import create_catalog_admin_blueprint


def fake_telegram_auth(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        g.telegram_user_id = "123456"
        return view(*args, **kwargs)
    return wrapped


class ArtistReleaseAdminFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "catalog.db"
        app = Flask(__name__)
        app.register_blueprint(
            create_catalog_admin_blueprint(
                require_telegram_user=fake_telegram_auth,
                admin_ids_provider=lambda: ["123456"],
                database_path=self.db_path,
                initialize=True,
            )
        )
        self.client = app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def test_create_artist_track_release_and_read_public_cards(self):
        artist_response = self.client.post(
            "/api/catalog/admin/artists",
            json={
                "name": "FX Test Artist",
                "artist_type": "project",
                "description": "A test project description",
                "verification_status": "verified",
                "visibility_status": "public",
                "image_url": "https://images.example/artist.jpg",
                "image_rights_status": "licensed",
                "external_ids": [{
                    "provider": "MusicBrainz",
                    "external_id": "artist-mbid-test",
                    "external_url": "https://musicbrainz.org/artist/artist-mbid-test",
                    "match_status": "confirmed",
                }],
            },
        )
        self.assertEqual(artist_response.status_code, 201, artist_response.get_json())
        artist = artist_response.get_json()
        artist_id = artist["id"]
        artist_public_id = artist["public_id"]

        track_response = self.client.post(
            "/api/catalog/admin/tracks",
            json={
                "title": "FX Test Song",
                "artists": [{"id": artist_id, "name": "FX Test Artist", "role": "primary"}],
                "version_type": "original",
                "verification_status": "verified",
                "visibility_status": "public",
                "artwork_url": "https://images.example/track.jpg",
                "artwork_rights_status": "licensed",
                "genre_ids": [],
                "primary_genre_id": None,
            },
        )
        self.assertEqual(track_response.status_code, 201, track_response.get_json())
        track_public_id = track_response.get_json()["public_id"]

        release_response = self.client.post(
            "/api/catalog/admin/releases",
            json={
                "title": "FX Test Single",
                "release_type": "single",
                "release_date": "2026-12-11",
                "date_precision": "day",
                "label": "Independent",
                "verification_status": "verified",
                "visibility_status": "public",
                "artist_ids": [artist_id],
                "tracks": [{
                    "public_id": track_public_id,
                    "disc_number": 1,
                    "track_number": 1,
                }],
                "artwork_url": "https://images.example/release.jpg",
                "artwork_rights_status": "licensed",
                "external_ids": [{
                    "provider": "MusicBrainz",
                    "external_id": "release-mbid-test",
                    "external_url": "https://musicbrainz.org/release/release-mbid-test",
                    "match_status": "confirmed",
                }],
            },
        )
        self.assertEqual(release_response.status_code, 201, release_response.get_json())
        release_public_id = release_response.get_json()["public_id"]

        artist_public_response = self.client.get("/api/catalog/artists/" + artist_public_id)
        self.assertEqual(artist_public_response.status_code, 200, artist_public_response.get_json())
        artist_card = artist_public_response.get_json()["item"]
        self.assertEqual(artist_card["name"], "FX Test Artist")
        self.assertEqual(artist_card["image_url"], "https://images.example/artist.jpg")
        self.assertEqual(artist_card["external_links"][0]["provider"], "MusicBrainz")
        self.assertEqual(artist_card["releases"][0]["public_id"], release_public_id)
        self.assertEqual(artist_card["tracks"][0]["public_id"], track_public_id)
        self.assertEqual(artist_card["tracks"][0]["release_public_id"], release_public_id)

        release_public_response = self.client.get("/api/catalog/releases/" + release_public_id)
        self.assertEqual(release_public_response.status_code, 200, release_public_response.get_json())
        release_card = release_public_response.get_json()["item"]
        self.assertEqual(release_card["title"], "FX Test Single")
        self.assertEqual(release_card["external_links"][0]["provider"], "MusicBrainz")
        self.assertEqual(release_card["artists"][0]["public_id"], artist_public_id)
        self.assertEqual(release_card["tracks"][0]["public_id"], track_public_id)

    def test_artist_and_release_are_hidden_until_verified_and_public(self):
        artist = self.client.post(
            "/api/catalog/admin/artists",
            json={"name": "Private Test Artist", "artist_type": "person"},
        )
        self.assertEqual(artist.status_code, 201, artist.get_json())
        artist_id = artist.get_json()["public_id"]
        hidden_artist = self.client.get("/api/catalog/artists/" + artist_id)
        self.assertEqual(hidden_artist.status_code, 404)

        # A release cannot be published with an unverified status.
        release = self.client.post(
            "/api/catalog/admin/releases",
            json={
                "title": "Draft Release",
                "release_type": "album",
                "verification_status": "needs_review",
                "visibility_status": "public",
                "artist_ids": [],
                "tracks": [],
            },
        )
        self.assertEqual(release.status_code, 400, release.get_json())


if __name__ == "__main__":
    unittest.main()
