"""Tests for the bounded audio-tag catalog indexer."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.catalog_db import connect_catalog_db, initialize_catalog_db
from backend import catalog_indexer


class CatalogIndexerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.catalog_path = Path(self.temp.name) / "catalog.db"
        initialize_catalog_db(self.catalog_path)
        self.catalog = connect_catalog_db(self.catalog_path)
        self.legacy = sqlite3.connect(":memory:")
        self.legacy.row_factory = sqlite3.Row
        self.legacy.execute(
            """CREATE TABLE tg_media (
                id INTEGER PRIMARY KEY,
                user_id TEXT,
                media_type TEXT,
                title TEXT,
                artist TEXT,
                file_id TEXT,
                file_path TEXT,
                file_name TEXT,
                mime_type TEXT,
                file_size_bytes INTEGER,
                duration_seconds INTEGER
            )"""
        )

    def tearDown(self):
        self.catalog.close()
        self.legacy.close()
        self.temp.cleanup()

    def add_media(self, media_id, *, user_id="1001", title="Трек.mp3",
                  artist="Telegram", size=1024, media_type="tg_audio"):
        self.legacy.execute(
            """INSERT INTO tg_media
               (id,user_id,media_type,title,artist,file_id,file_path,file_name,
                mime_type,file_size_bytes,duration_seconds)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                media_id, user_id, media_type, title, artist,
                "secret-file-id-{}".format(media_id), "audio/file_{}".format(media_id),
                title, "audio/mpeg", size, 180,
            ),
        )
        self.legacy.commit()

    @staticmethod
    def metadata(title="Вечный двигатель", artist="Oxxxymiron",
                 album="Красота и уродство", track_number=3, isrc="QZXXX2100001"):
        return {
            "title": title,
            "artist": artist,
            "album_artist": artist,
            "primary_artist": artist,
            "album": album,
            "date": "2021-12-01",
            "year": 2021,
            "genres": ["Хип-хоп", "Rap"],
            "track_number": track_number,
            "track_total": 14,
            "disc_number": 1,
            "isrc": isrc,
            "duration_ms": 183456,
            "bitrate_kbps": 320,
            "sample_rate_hz": 44100,
        }

    def test_queue_is_idempotent_and_indexes_shared_artist_album_track(self):
        self.add_media(1)
        self.add_media(2, user_id="2002", title="Вечный двигатель.mp3")
        self.assertTrue(catalog_indexer.enqueue_media_for_indexing(self.catalog, 1, "1001"))
        self.assertFalse(catalog_indexer.enqueue_media_for_indexing(self.catalog, 1, "1001"))
        self.assertTrue(catalog_indexer.enqueue_media_for_indexing(self.catalog, 2, "2002"))

        with patch.object(
            catalog_indexer, "extract_audio_metadata",
            return_value=self.metadata(),
        ):
            result = catalog_indexer.process_index_batch(
                self.catalog, self.legacy,
                lambda media_id, owner: b"fake audio bytes",
                limit=2,
            )

        self.assertEqual(result, {
            "processed": 2, "done": 2, "skipped": 0, "retry": 0, "failed": 0
        }, msg=[dict(row) for row in self.catalog.execute("SELECT status,last_error FROM catalog_index_jobs").fetchall()])
        self.assertEqual(self.catalog.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 1)
        self.assertEqual(self.catalog.execute("SELECT COUNT(*) FROM releases").fetchone()[0], 1)
        self.assertEqual(self.catalog.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], 1)
        self.assertEqual(self.catalog.execute("SELECT COUNT(*) FROM release_tracks").fetchone()[0], 1)
        self.assertEqual(self.catalog.execute("SELECT COUNT(*) FROM audio_sources").fetchone()[0], 2)

        artist = self.catalog.execute("SELECT * FROM artists").fetchone()
        release = self.catalog.execute("SELECT * FROM releases").fetchone()
        track = self.catalog.execute("SELECT * FROM tracks").fetchone()
        self.assertEqual(artist["name"], "Oxxxymiron")
        self.assertEqual(release["title"], "Красота и уродство")
        self.assertEqual(track["title"], "Вечный двигатель")
        for entity in (artist, release, track):
            self.assertEqual(entity["visibility_status"], "public")
            self.assertEqual(entity["verification_status"], "needs_review")
            self.assertEqual(entity["metadata_origin"], "audio_tags")

        genres = [
            row["name"] for row in self.catalog.execute(
                """SELECT g.name FROM track_genres tg
                   JOIN genres g ON g.id=tg.genre_id
                   ORDER BY tg.is_primary DESC, g.name"""
            )
        ]
        self.assertEqual(genres, ["Хип-хоп", "Rap"])

        sources = self.catalog.execute("SELECT * FROM audio_sources ORDER BY id").fetchall()
        self.assertEqual(
            [row["external_source_id"] for row in sources],
            ["fx-tg-media:1", "fx-tg-media:2"],
        )
        for source in sources:
            self.assertEqual(source["provider"], "FX Personal Media")
            self.assertEqual(source["rights_status"], "personal")
            self.assertEqual(source["availability_status"], "available")
            self.assertIsNone(source["telegram_file_id"])
            self.assertIsNone(source["telegram_chat_id"])

        self.assertEqual(catalog_indexer.get_indexer_status(self.catalog)["done"], 2)

    def test_missing_tags_skip_cleanly_without_creating_catalog_entities(self):
        self.add_media(3, title="voice.mp3", artist="Telegram")
        catalog_indexer.enqueue_media_for_indexing(self.catalog, 3, "1001")
        with patch.object(catalog_indexer, "extract_audio_metadata", return_value=None):
            result = catalog_indexer.process_index_batch(
                self.catalog, self.legacy, lambda media_id, owner: b"audio", limit=1
            )
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(self.catalog.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 0)
        job = self.catalog.execute("SELECT status,last_error FROM catalog_index_jobs").fetchone()
        self.assertEqual(job["status"], "skipped")
        self.assertEqual(job["last_error"], "missing_title_or_artist_tags")

    def test_files_over_telegram_bot_limit_are_skipped_before_download(self):
        self.add_media(4, size=catalog_indexer.MAX_TELEGRAM_BOT_FILE_BYTES + 1)
        self.assertTrue(catalog_indexer.enqueue_media_for_indexing(self.catalog, 4, "1001"))
        downloaded = []
        result = catalog_indexer.process_index_batch(
            self.catalog, self.legacy,
            lambda media_id, owner: downloaded.append(media_id) or b"audio",
            limit=1,
        )
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(downloaded, [])
        job = self.catalog.execute("SELECT last_error FROM catalog_index_jobs").fetchone()
        self.assertEqual(job["last_error"], "telegram_bot_api_file_limit_20mb")

    def test_download_errors_are_retried_with_backoff(self):
        self.add_media(5)
        catalog_indexer.enqueue_media_for_indexing(self.catalog, 5, "1001")
        result = catalog_indexer.process_index_batch(
            self.catalog, self.legacy, lambda media_id, owner: None, limit=1
        )
        self.assertEqual(result["retry"], 1)
        job = self.catalog.execute("SELECT status,attempts,last_error FROM catalog_index_jobs").fetchone()
        self.assertEqual(job["status"], "pending")
        self.assertEqual(job["attempts"], 1)
        self.assertEqual(job["last_error"], "download_unavailable_or_proxy_error")

    def test_backfill_enqueues_old_audio_in_bounded_batches(self):
        for media_id in range(10, 15):
            self.add_media(media_id, user_id=str(1000 + media_id))
        first = catalog_indexer.enqueue_unindexed_media(self.catalog, self.legacy, limit=2)
        second = catalog_indexer.enqueue_unindexed_media(self.catalog, self.legacy, limit=2)
        self.assertEqual(first, 2)
        self.assertEqual(second, 2)
        self.assertEqual(
            self.catalog.execute("SELECT COUNT(*) FROM catalog_index_jobs").fetchone()[0],
            4,
        )


if __name__ == "__main__":
    unittest.main()
