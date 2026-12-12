import json
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

from flask import Flask, g, request

from backend.account_social import create_account_social_blueprint


class AccountSocialApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "social.db"
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE users (
                    user_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    public_id TEXT,
                    display_name TEXT,
                    telegram_username TEXT,
                    avatar_url TEXT
                );
                CREATE UNIQUE INDEX idx_users_public_id
                    ON users(public_id) WHERE public_id IS NOT NULL AND public_id != '';
                CREATE TABLE user_identities (
                    provider TEXT NOT NULL,
                    provider_user_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(provider, provider_user_id),
                    UNIQUE(user_id, provider),
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                CREATE TABLE backups (
                    user_id TEXT PRIMARY KEY,
                    data TEXT
                );
                CREATE TABLE fx_friendships (
                    user_id TEXT NOT NULL,
                    friend_user_id TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending', 'accepted')),
                    requested_by TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(user_id, friend_user_id),
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY(friend_user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    CHECK(user_id != friend_user_id)
                );
                CREATE INDEX idx_fx_friendships_incoming
                    ON fx_friendships(friend_user_id, status, requested_by);
                CREATE TABLE fx_user_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    public_id TEXT NOT NULL UNIQUE,
                    user_id TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                CREATE INDEX idx_fx_user_posts_user_created
                    ON fx_user_posts(user_id, id DESC);
                """
            )

        @contextmanager
        def db_session():
            conn = sqlite3.connect(self.db_path, timeout=5)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

        self.db_session = db_session

        def ensure_user_identity(conn, telegram_id):
            internal_id = "tg:" + str(telegram_id)
            now = "2026-12-13T00:00:00+00:00"
            conn.execute(
                "INSERT OR IGNORE INTO users(user_id, created_at, updated_at) VALUES (?, ?, ?)",
                (internal_id, now, now),
            )
            conn.execute(
                """INSERT OR IGNORE INTO user_identities
                   (provider, provider_user_id, user_id, created_at)
                   VALUES ('telegram', ?, ?, ?)""",
                (str(telegram_id), internal_id, now),
            )
            return internal_id

        self.ensure_user_identity = ensure_user_identity

        def require_test_user(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                telegram_id = request.headers.get("X-Test-User")
                if not telegram_id:
                    from flask import jsonify
                    return jsonify({"status": "error"}), 401
                g.telegram_user_id = telegram_id
                g.telegram_user = {
                    "first_name": "Test User",
                    "username": "user" + telegram_id,
                    "photo_url": "",
                }
                with self.db_session() as conn:
                    self.ensure_user_identity(conn, telegram_id)
                return func(*args, **kwargs)
            return wrapper

        app = Flask(__name__)
        app.register_blueprint(create_account_social_blueprint(
            require_telegram_user=require_test_user,
            db_session=self.db_session,
            ensure_user_identity=self.ensure_user_identity,
            utc_now=lambda: "2026-12-13T00:00:00+00:00",
            is_admin_provider=lambda telegram_id: str(telegram_id) == "101",
        ))
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def request_as(self, telegram_id, method, url, json_body=None):
        return self.client.open(
            url,
            method=method,
            json=json_body,
            headers={"X-Test-User": str(telegram_id)},
        )

    def get_public_profile(self, fx_id):
        return self.client.get("/api/profiles/" + fx_id)

    def test_fx_ids_friend_requests_and_text_posts(self):
        a = self.request_as("101", "GET", "/api/account/profile").get_json()
        b = self.request_as("202", "GET", "/api/account/profile").get_json()
        self.assertRegex(a["fx_id"], r"^FX-[A-F0-9]{10}$")
        self.assertRegex(b["fx_id"], r"^FX-[A-F0-9]{10}$")
        self.assertNotEqual(a["fx_id"], b["fx_id"])
        self.assertTrue(a["is_admin"])
        self.assertFalse(b["is_admin"])
        public_a = self.get_public_profile(a["fx_id"]).get_json()
        self.assertTrue(public_a["is_admin"])
        self.assertEqual(public_a["counts"]["public_playlists"], 0)

        sent = self.request_as("101", "POST", "/api/account/friends", {"fx_id": b["fx_id"]})
        self.assertEqual(sent.status_code, 200)
        incoming = self.request_as("202", "GET", "/api/account/profile").get_json()
        self.assertEqual(incoming["counts"]["friends"], 0)
        self.assertEqual(incoming["incoming_requests"][0]["fx_id"], a["fx_id"])

        accepted = self.request_as(
            "202", "POST", "/api/account/friends/" + a["fx_id"] + "/accept", {}
        )
        self.assertEqual(accepted.status_code, 200)
        a_after = self.request_as("101", "GET", "/api/account/profile").get_json()
        b_after = self.request_as("202", "GET", "/api/account/profile").get_json()
        self.assertEqual(a_after["counts"]["friends"], 1)
        self.assertEqual(b_after["counts"]["friends"], 1)

        post = self.request_as("101", "POST", "/api/account/posts", {"body": "Hello FX!"})
        self.assertEqual(post.status_code, 201)
        public = self.get_public_profile(a["fx_id"]).get_json()
        self.assertEqual(public["counts"]["posts"], 1)
        self.assertEqual(public["posts"][0]["body"], "Hello FX!")
        self.assertNotIn("101", json.dumps(public))

    def test_missing_telegram_photo_does_not_clear_saved_avatar(self):
        profile = self.request_as("404", "GET", "/api/account/profile").get_json()
        with self.db_session() as conn:
            conn.execute(
                "UPDATE users SET avatar_url=? WHERE public_id=?",
                ("https://images.example.org/preserved-avatar.jpg", profile["fx_id"]),
            )
        refreshed = self.request_as("404", "GET", "/api/account/profile").get_json()
        self.assertEqual(
            refreshed["avatar_url"],
            "https://images.example.org/preserved-avatar.jpg",
        )

    def test_public_playlist_only_exposes_safe_metadata(self):
        profile = self.request_as("303", "GET", "/api/account/profile").get_json()
        owner_fx_id = profile["fx_id"]
        private_and_public = {
            "tracks": [],
            "playlists": [
                {
                    "id": "secret-list",
                    "name": "Private playlist",
                    "visibility": "private",
                    "tracks": [{"title": "Secret", "url": "https://private.invalid/file"}],
                },
                {
                    "id": "shared-list",
                    "name": "Public playlist",
                    "visibility": "public",
                    "cover": "https://images.example.org/cover.jpg",
                    "tracks": [{
                        "title": "Shared song",
                        "artist": "Artist",
                        "duration": 205,
                        "cover": "https://images.example.org/song.jpg",
                        "url": "https://private.invalid/audio.mp3",
                        "file_id": "telegram-file-secret",
                        "file_unique_id": "telegram-unique-secret",
                    }],
                },
            ],
        }
        with self.db_session() as conn:
            conn.execute(
                "INSERT INTO backups(user_id, data) VALUES (?, ?)",
                ("test_303", json.dumps(private_and_public)),
            )

        public = self.get_public_profile(owner_fx_id).get_json()
        self.assertEqual([item["id"] for item in public["playlists"]], ["shared-list"])

        response = self.client.get("/api/playlists/" + owner_fx_id + "/shared-list")
        self.assertEqual(response.status_code, 200)
        track = response.get_json()["playlist"]["tracks"][0]
        self.assertEqual(track["title"], "Shared song")
        self.assertEqual(track["catalog_track_id"], "")
        self.assertEqual(track["catalog_artist_public_id"], "")
        self.assertNotIn("url", track)
        self.assertNotIn("file_id", track)
        self.assertNotIn("file_unique_id", track)
        self.assertNotIn("private.invalid", json.dumps(response.get_json()))

        private_response = self.client.get("/api/playlists/" + owner_fx_id + "/secret-list")
        self.assertEqual(private_response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
