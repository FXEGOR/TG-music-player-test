"""Tests for public FX catalog search and publication visibility."""
import sqlite3
import unittest

from backend.catalog_public import (\n    get_public_track_audio_source,\n    get_public_telegram_audio_source,\n    list_public_playable_tracks,\n    search_public_tracks,\n)


class PublicCatalogSearchTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE artists (
                id INTEGER PRIMARY KEY, public_id TEXT, name TEXT,
                verification_status TEXT, visibility_status TEXT
            );
            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT,
                version_label TEXT, version_type TEXT, duration_ms INTEGER,
                verification_status TEXT, visibility_status TEXT
            );
            CREATE TABLE track_artists (
                track_id INTEGER, artist_id INTEGER, role TEXT, position INTEGER
            );
            CREATE TABLE releases (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT,
                release_date TEXT, verification_status TEXT, visibility_status TEXT
            );
            CREATE TABLE release_tracks (track_id INTEGER, release_id INTEGER);
            CREATE TABLE artwork_assets (
                id INTEGER PRIMARY KEY, source_url TEXT, rights_status TEXT
            );
            CREATE TABLE track_artworks (
                track_id INTEGER, artwork_id INTEGER, is_primary INTEGER,
                position INTEGER, artwork_id_alias INTEGER
            );
            CREATE TABLE audio_sources (
                id INTEGER PRIMARY KEY, track_id INTEGER, source_type TEXT,
                source_url TEXT, telegram_file_id TEXT, mime_type TEXT,
                availability_status TEXT, rights_status TEXT, provider TEXT
            );
            """
        )
        self.conn.execute(
            "INSERT INTO artists VALUES (1,'artist-public','Станция Метро','verified','public')"
        )
        self.conn.execute(
            "INSERT INTO artists VALUES (2,'artist-private','Закрытый проект','verified','private')"
        )
        self.conn.execute(
            """INSERT INTO tracks
               (id,public_id,title,version_label,version_type,duration_ms,verification_status,visibility_status)
               VALUES (10,'track-public','Ласточки',NULL,'original',182000,'verified','public')"""
        )
        self.conn.execute(
            """INSERT INTO tracks
               (id,public_id,title,version_label,version_type,duration_ms,verification_status,visibility_status)
               VALUES (11,'track-private','Скрытая песня',NULL,'original',180000,'verified','private')"""
        )
        self.conn.execute(
            """INSERT INTO tracks
               (id,public_id,title,version_label,version_type,duration_ms,verification_status,visibility_status)
               VALUES (12,'track-review','Черновая песня',NULL,'original',180000,'needs_review','public')"""
        )
        self.conn.execute(
            "INSERT INTO track_artists VALUES (10,1,'primary',0)"
        )
        self.conn.execute(
            "INSERT INTO track_artists VALUES (11,2,'primary',0)"
        )
        self.conn.execute(
            "INSERT INTO releases VALUES (20,'release-public','Первый релиз','2026-01-01','verified','public')"
        )
        self.conn.execute("INSERT INTO release_tracks VALUES (10,20)")
        self.conn.execute(
            "INSERT INTO artwork_assets VALUES (30,'https://img.example/licensed.jpg','licensed')"
        )
        self.conn.execute(
            "INSERT INTO artwork_assets VALUES (31,'https://img.example/unknown.jpg','unknown')"
        )
        self.conn.execute("INSERT INTO track_artworks VALUES (10,30,1,0,NULL)")
        self.conn.execute("INSERT INTO track_artworks VALUES (10,31,0,1,NULL)")
        # A private Telegram source must never leak through public catalog search.
        self.conn.execute(
            """INSERT INTO audio_sources
               (id,track_id,source_type,telegram_file_id,mime_type,
                availability_status,rights_status,provider)
               VALUES (40,10,'telegram','secret-telegram-file-id','audio/mpeg',
                       'available','personal','FX Personal Media')"""
        )
        self.conn.execute(
            """INSERT INTO audio_sources
               (id,track_id,source_type,telegram_file_id,mime_type,
                availability_status,rights_status,provider)
               VALUES (41,10,'telegram','PUBLIC_FILE_ID','audio/mpeg',
                       'available','licensed','FX Shared Archive')"""
        )

    def tearDown(self):
        self.conn.close()

    def test_only_public_and_verified_tracks_are_returned(self):
        results = search_public_tracks(self.conn, "Ласточки")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["public_id"], "track-public")
        self.assertEqual(results[0]["title"], "Ласточки")

    def test_search_is_unicode_case_insensitive_for_artist_and_release(self):
        self.assertEqual(
            [x["public_id"] for x in search_public_tracks(self.conn, "СТАНЦИЯ")],
            ["track-public"],
        )
        self.assertEqual(
            [x["public_id"] for x in search_public_tracks(self.conn, "ПЕРВЫЙ РЕЛИЗ")],
            ["track-public"],
        )

    def test_public_result_contains_only_permitted_metadata(self):
        result = search_public_tracks(self.conn, "Ласточки")[0]
        self.assertEqual(result["artist_names"], "Станция Метро")
        self.assertEqual(result["primary_artist_public_id"], "artist-public")
        self.assertEqual(result["release_public_id"], "release-public")
        self.assertEqual(result["artwork_url"], "https://img.example/licensed.jpg")
        self.assertNotIn("telegram_file_id", result)
        self.assertNotIn("rights_status", result)
        self.assertNotIn("audio_sources", result)

    def test_private_artwork_is_not_returned(self):
        self.conn.execute("DELETE FROM track_artworks WHERE artwork_id=30")
        result = search_public_tracks(self.conn, "Ласточки")[0]
        self.assertIsNone(result["artwork_url"])


    def test_discovery_feed_lists_only_public_tracks_with_shareable_audio(self):
        items = list_public_playable_tracks(self.conn)
        self.assertEqual([item["public_id"] for item in items], ["track-public"])
        self.assertEqual(items[0]["artist_names"], "Станция Метро")
        self.assertEqual(items[0]["artwork_url"], "https://img.example/licensed.jpg")
        self.assertNotIn("telegram_file_id", items[0])
        self.assertNotIn("source_id", items[0])
        self.assertNotIn("audio_sources", items[0])

    def test_public_audio_source_lookup_excludes_personal_and_unpublished_sources(self):
        source = get_public_track_audio_source(self.conn, "track-public")
        self.assertEqual(source["id"], 41)
        self.assertEqual(source["telegram_file_id"], "PUBLIC_FILE_ID")
        stream_source = get_public_telegram_audio_source(self.conn, 41)
        self.assertEqual(stream_source["telegram_file_id"], "PUBLIC_FILE_ID")
        self.assertIsNone(get_public_telegram_audio_source(self.conn, 40))
        self.conn.execute(
            "UPDATE tracks SET visibility_status='private' WHERE id=10"
        )
        self.assertIsNone(get_public_track_audio_source(self.conn, "track-public"))
        self.assertIsNone(get_public_telegram_audio_source(self.conn, 41))

    def test_short_query_and_wildcard_characters(self):
        self.assertEqual(search_public_tracks(self.conn, "л"), [])
        self.assertEqual(search_public_tracks(self.conn, "%"), [])


if __name__ == "__main__":
    unittest.main()
