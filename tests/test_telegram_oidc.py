import json
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from flask import Flask

from backend.telegram_oidc import (
    create_telegram_oidc_blueprint,
    ensure_telegram_oidc_schema,
    hash_auth_token,
    _user_data_from_claims,
)


class TelegramOidcBrowserLoginTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "auth.db"
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.executescript(
                """
                CREATE TABLE users (
                    user_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE user_identities (
                    provider TEXT NOT NULL,
                    provider_user_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(provider, provider_user_id),
                    UNIQUE(user_id, provider),
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );
                """
            )
            ensure_telegram_oidc_schema(conn)

        @contextmanager
        def db_session():
            conn = sqlite3.connect(self.db_path, timeout=5)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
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
            now = "2026-12-19T00:00:00+00:00"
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

        app = Flask(__name__)
        app.register_blueprint(create_telegram_oidc_blueprint(
            db_session=self.db_session,
            ensure_user_identity=self.ensure_user_identity,
            client_id="123456789",
            client_secret="test-secret-not-a-real-secret",
            redirect_uri="https://api.example.test/api/auth/telegram/callback",
            frontend_url="https://fx.example.test/",
            utc_now=lambda: "2026-12-19T00:00:00+00:00",
        ))
        self.app = app
        self.client = app.test_client()
        self.base_url = "https://api.example.test"

    def tearDown(self):
        self.temp_dir.cleanup()

    def start_login(self):
        response = self.client.get("/api/auth/telegram/start", base_url=self.base_url)
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response.location).query)
        self.assertEqual(query["client_id"], ["123456789"])
        self.assertEqual(query["redirect_uri"], ["https://api.example.test/api/auth/telegram/callback"])
        self.assertEqual(query["response_type"], ["code"])
        self.assertEqual(query["scope"], ["openid profile"])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertTrue(query["code_challenge"][0])
        self.assertTrue(response.headers.get("Set-Cookie", "").startswith("fx_telegram_oidc_state="))
        return query["state"][0]

    def test_browser_login_creates_single_use_server_session_and_reuses_telegram_identity(self):
        state = self.start_login()
        with self.db_session() as conn:
            state_row = conn.execute(
                "SELECT nonce FROM telegram_oidc_states WHERE state_hash=?",
                (hash_auth_token(state),),
            ).fetchone()
        self.assertIsNotNone(state_row)
        nonce = str(state_row["nonce"])

        claims = {
            "id": "987654321",
            "sub": "987654321",
            "nonce": nonce,
            "given_name": "FX",
            "family_name": "Listener",
            "preferred_username": "fx_listener",
        }
        with patch("backend.telegram_oidc._exchange_telegram_code", return_value=claims) as exchange:
            callback = self.client.get(
                "/api/auth/telegram/callback",
                base_url=self.base_url,
                query_string={"code": "telegram-authorization-code", "state": state},
                follow_redirects=False,
            )
        exchange.assert_called_once()
        self.assertEqual(callback.status_code, 302)
        self.assertTrue(callback.location.startswith("https://fx.example.test/"))
        handoff_code = parse_qs(urlsplit(callback.location).query)["fx_login_code"][0]

        redeemed = self.client.post(
            "/api/auth/telegram/exchange",
            base_url=self.base_url,
            json={"code": handoff_code},
        )
        self.assertEqual(redeemed.status_code, 200)
        payload = redeemed.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["token_type"], "Bearer")
        self.assertEqual(payload["expires_in"], 30 * 24 * 60 * 60)
        token = payload["access_token"]

        with self.db_session() as conn:
            session = conn.execute(
                "SELECT user_id, telegram_user_id, user_data FROM auth_sessions WHERE token_hash=?",
                (hash_auth_token(token),),
            ).fetchone()
            identity = conn.execute(
                "SELECT user_id FROM user_identities WHERE provider='telegram' AND provider_user_id=?",
                ("987654321",),
            ).fetchone()
            code_count = conn.execute(
                "SELECT COUNT(*) FROM telegram_auth_codes WHERE code_hash=?",
                (hash_auth_token(handoff_code),),
            ).fetchone()[0]

        self.assertEqual(session["user_id"], "tg:987654321")
        self.assertEqual(session["telegram_user_id"], "987654321")
        self.assertEqual(identity["user_id"], "tg:987654321")
        self.assertEqual(json.loads(session["user_data"])["username"], "fx_listener")
        self.assertEqual(code_count, 0)

        replay = self.client.post(
            "/api/auth/telegram/exchange",
            base_url=self.base_url,
            json={"code": handoff_code},
        )
        self.assertEqual(replay.status_code, 400)

    def test_callback_rejects_state_not_bound_to_browser_cookie(self):
        state = self.start_login()
        other_browser = self.app.test_client()
        response = other_browser.get(
            "/api/auth/telegram/callback",
            base_url=self.base_url,
            query_string={"code": "code", "state": state},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(parse_qs(urlsplit(response.location).query)["fx_login_error"], ["invalid_state"])

    def test_user_mapping_requires_telegram_profile_id_not_oidc_subject(self):
        with self.assertRaises(ValueError):
            _user_data_from_claims({"sub": "987654321"})

    def test_invalid_or_expired_handoff_code_is_rejected(self):
        response = self.client.post(
            "/api/auth/telegram/exchange",
            base_url=self.base_url,
            json={"code": "not-a-valid-code"},
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
