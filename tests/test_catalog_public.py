"""Tests for public FX catalog search and publication visibility."""
import sqlite3
import unittest

from backend.catalog_public import search_public_tracks


class PublicCatalogSearchTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE artists (
                id INTEGER PRIMARY KEY, public_id TEXT, name TEXT,
                verification_status TEXT, visibility_status TEXT,
                metadata_origin TEXT NOT NULL DEFAULT 'manual'
            );
            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT,
                version_label TEXT, version_type TEXT, duration_ms INTEGER,
                verification_status TEXT, visibility_status TEXT,
                metadata_origin TEXT NOT NULL DEFAULT 'manual'
            );
            CREATE TABLE track_artists (
                track_id INTEGER, artist_id INTEGER, role TEXT, position INTEGER
            );
            CREATE TABLE releases (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT,
                release_date TEXT, verification_status TEXT, visibility_status TEXT,
                metadata_origin TEXT NOT NULL DEFAULT 'manual'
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
                id INTEGER PRIMARY KEY, track_id INTEGER, telegram_file_id TEXT,
                rights_status TEXT, provider TEXT
            );
            """
        )
        self.conn.execute(
            "INSERT INTO artists VALUES (1,'artist-public','Станция Метро','verified','public','manual')"
        )
        self.conn.execute(
            "INSERT INTO artists VALUES (2,'artist-private','Закрытый проект','verified','private','manual')"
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
            "INSERT INTO releases VALUES (20,'release-public','Первый релиз','2026-01-01','verified','public','manual')"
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
        self.conn.execute(
            "INSERT INTO artists VALUES (3,'artist-auto','Авто Исполнитель','needs_review','public','audio_tags')"
        )
        self.conn.execute(
            """INSERT INTO tracks
               (id,public_id,title,version_label,version_type,duration_ms,
                verification_status,visibility_status,metadata_origin)
               VALUES (13,'track-auto','Авто песня',NULL,'original',181000,
                       'needs_review','public','audio_tags')"""
        )
        self.conn.execute("INSERT INTO track_artists VALUES (13,3,'primary',0)")
        self.conn.execute(
            """INSERT INTO releases
               (id,public_id,title,release_date,verification_status,visibility_status,metadata_origin)
               VALUES (21,'release-auto','Авто альбом','2026-02-01',
                       'needs_review','public','audio_tags')"""
        )
        self.conn.execute("INSERT INTO release_tracks VALUES (13,21)")
        # A private Telegram source must never leak through public catalog search.
        self.conn.execute(
            "INSERT INTO audio_sources VALUES (40,10,'secret-telegram-file-id','personal','FX Personal Media')"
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

    def test_auto_indexed_tag_cards_are_visible_but_marked_as_automatic(self):
        results = search_public_tracks(self.conn, "Авто альбом")
        self.assertEqual([item["public_id"] for item in results], ["track-auto"])
        self.assertEqual(results[0]["artist_names"], "Авто Исполнитель")
        self.assertEqual(results[0]["primary_artist_public_id"], "artist-auto")
        self.assertEqual(results[0]["release_public_id"], "release-auto")
        self.assertEqual(results[0]["metadata_origin"], "audio_tags")
        self.assertEqual(results[0]["verification_status"], "needs_review")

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

    def test_short_query_and_wildcard_characters(self):
        self.assertEqual(search_public_tracks(self.conn, "л"), [])
        self.assertEqual(search_public_tracks(self.conn, "%"), [])


if __name__ == "__main__":
    unittest.main()
