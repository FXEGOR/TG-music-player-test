"""Public artist and release card privacy and relationship tests."""
import sqlite3
import unittest

from backend.catalog_public_entities import get_public_artist, get_public_release, list_public_artists, list_public_releases, lookup_public_collection_artists


class PublicCatalogEntitiesTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE artists (
                id INTEGER PRIMARY KEY, public_id TEXT, name TEXT, artist_type TEXT,
                disambiguation TEXT, description TEXT, country_code TEXT, begin_date TEXT,
                end_date TEXT, verification_status TEXT, visibility_status TEXT,
                updated_at TEXT, featured_order INTEGER
            );
            CREATE TABLE artist_aliases (
                id INTEGER PRIMARY KEY, artist_id INTEGER, alias TEXT, locale TEXT, alias_type TEXT
            );
            CREATE TABLE genres (
                id INTEGER PRIMARY KEY, name TEXT, slug TEXT
            );
            CREATE TABLE artist_genres (
                artist_id INTEGER, genre_id INTEGER, is_primary INTEGER,
                confidence REAL, source_note TEXT
            );
            CREATE TABLE artist_external_ids (
                id INTEGER PRIMARY KEY, artist_id INTEGER, provider TEXT, external_id TEXT,
                external_url TEXT, match_status TEXT
            );
            CREATE TABLE releases (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT, release_type TEXT,
                release_date TEXT, date_precision TEXT, country_code TEXT, label TEXT,
                catalog_number TEXT, disambiguation TEXT, verification_status TEXT,
                visibility_status TEXT
            );
            CREATE TABLE release_external_ids (
                id INTEGER PRIMARY KEY, release_id INTEGER, provider TEXT, external_id TEXT,
                external_url TEXT, match_status TEXT
            );
            CREATE TABLE release_artists (
                release_id INTEGER, artist_id INTEGER, role TEXT, position INTEGER
            );
            CREATE TABLE tracks (
                id INTEGER PRIMARY KEY, public_id TEXT, title TEXT, version_label TEXT,
                version_type TEXT, duration_ms INTEGER, verification_status TEXT,
                visibility_status TEXT
            );
            CREATE TABLE track_artists (
                track_id INTEGER, artist_id INTEGER, role TEXT, position INTEGER
            );
            CREATE TABLE release_tracks (
                id INTEGER PRIMARY KEY, release_id INTEGER, track_id INTEGER,
                disc_number INTEGER, track_number INTEGER, track_title_override TEXT
            );
            CREATE TABLE artwork_assets (
                id INTEGER PRIMARY KEY, source_url TEXT, rights_status TEXT, provider TEXT
            );
            CREATE TABLE artist_images (
                artist_id INTEGER, artwork_id INTEGER, is_primary INTEGER, position INTEGER
            );
            CREATE TABLE release_artworks (
                release_id INTEGER, artwork_id INTEGER, is_primary INTEGER, position INTEGER
            );
            CREATE TABLE track_artworks (
                track_id INTEGER, artwork_id INTEGER, is_primary INTEGER, position INTEGER
            );
            CREATE TABLE audio_sources (
                id INTEGER PRIMARY KEY, track_id INTEGER, telegram_file_id TEXT,
                rights_status TEXT, provider TEXT
            );
            """
        )
        self.conn.executemany(
            """INSERT INTO artists
               (id,public_id,name,artist_type,description,verification_status,visibility_status)
               VALUES (?,?,?,?,?,'verified',?)""",
            [
                (1, "artist-public", "Станция Метро", "group", "Описание группы", "public"),
                (2, "artist-private", "Private Artist", "person", "Private profile", "private"),
            ],
        )
        self.conn.execute(
            """INSERT INTO releases
               (id,public_id,title,release_type,release_date,date_precision,label,
                verification_status,visibility_status)
               VALUES (10,'release-public','Первый релиз','ep','2026-03-01','day',
                       'FX Label','verified','public')"""
        )
        self.conn.execute(
            """INSERT INTO releases
               (id,public_id,title,release_type,verification_status,visibility_status)
               VALUES (11,'release-private','Закрытый релиз','album','verified','private')"""
        )
        self.conn.executemany(
            """INSERT INTO tracks
               (id,public_id,title,version_type,duration_ms,verification_status,visibility_status)
               VALUES (?,?,?,?,?,'verified',?)""",
            [
                (20, "track-public", "Ласточки", "original", 181000, "public"),
                (21, "track-private", "Скрытый трек", "original", 182000, "private"),
            ],
        )
        self.conn.execute("INSERT INTO track_artists VALUES (20,1,'primary',0)")
        self.conn.execute("INSERT INTO track_artists VALUES (21,1,'primary',0)")
        self.conn.execute("INSERT INTO release_artists VALUES (10,1,'primary',0)")
        self.conn.execute("INSERT INTO release_tracks VALUES (100,10,20,1,1,NULL)")
        self.conn.execute("INSERT INTO release_tracks VALUES (101,11,20,1,1,NULL)")
        self.conn.execute(
            "INSERT INTO artist_aliases VALUES (1,1,'СМ','ru','short_name')"
        )
        self.conn.execute("INSERT INTO genres VALUES (1,'Indie Rock','indie-rock')")
        self.conn.execute("INSERT INTO artist_genres VALUES (1,1,1,0.7,'MusicBrainz')")
        self.conn.execute(
            "INSERT INTO artist_external_ids VALUES (1,1,'VK','artist-1','https://vk.com/artist1','confirmed')"
        )
        self.conn.execute(
            "INSERT INTO artist_external_ids VALUES (2,1,'SoundCloud','artist-2','https://soundcloud.com/artist2','suggested')"
        )
        self.conn.execute(
            "INSERT INTO release_external_ids VALUES (1,10,'MusicBrainz','release-mbid','https://musicbrainz.org/release/1','confirmed')"
        )
        self.conn.execute(
            "INSERT INTO artwork_assets (id,source_url,rights_status) VALUES (1,'https://img.example/licensed.jpg','licensed')"
        )
        self.conn.execute(
            "INSERT INTO artwork_assets (id,source_url,rights_status) VALUES (2,'https://img.example/unknown.jpg','unknown')"
        )
        self.conn.execute("INSERT INTO artist_images VALUES (1,1,1,0)")
        self.conn.execute("INSERT INTO release_artworks VALUES (10,2,1,0)")
        self.conn.execute(
            """INSERT INTO releases
               (id,public_id,title,release_type,release_date,date_precision,
                verification_status,visibility_status)
               VALUES (12,'release-review','Черновик','single','2026-04-01','day',
                       'needs_review','public')"""
        )
        self.conn.execute("INSERT INTO track_artworks VALUES (20,1,1,0)")
        self.conn.execute(
            "INSERT INTO audio_sources VALUES (1,20,'PRIVATE_TELEGRAM_FILE_ID','personal','FX Personal Media')"
        )

    def tearDown(self):
        self.conn.close()

    def test_public_artist_returns_only_public_relations(self):
        artist = get_public_artist(self.conn, "artist-public")
        self.assertIsNotNone(artist)
        self.assertEqual(artist["name"], "Станция Метро")
        self.assertEqual(artist["image_url"], "https://img.example/licensed.jpg")
        self.assertEqual([x["provider"] for x in artist["external_links"]], ["VK"])
        self.assertEqual([x["alias"] for x in artist["aliases"]], ["СМ"])
        self.assertEqual([x["name"] for x in artist["genres"]], ["Indie Rock"])
        self.assertEqual([x["public_id"] for x in artist["releases"]], ["release-public"])
        self.assertEqual([x["public_id"] for x in artist["tracks"]], ["track-public"])
        self.assertNotIn("PRIVATE_TELEGRAM_FILE_ID", repr(artist))

    def test_featured_artists_are_listed_before_recently_updated_artists(self):
        self.conn.execute("UPDATE artists SET featured_order=5 WHERE id=1")
        self.conn.execute(
            """INSERT INTO artists
               (id,public_id,name,artist_type,verification_status,visibility_status,updated_at,featured_order)
               VALUES (3,'artist-featured','Featured Artist','person','verified','public','2026-01-01',1)"""
        )
        items = list_public_artists(self.conn, limit=10)
        self.assertEqual(
            [item["public_id"] for item in items],
            ["artist-featured", "artist-public"],
        )

    def test_artist_image_can_use_catalog_unknown_image_asset(self):
        self.conn.execute("DELETE FROM artist_images WHERE artist_id=1")
        self.conn.execute("INSERT INTO artist_images VALUES (1,2,1,0)")
        artist = get_public_artist(self.conn, "artist-public")
        self.assertEqual(artist["image_url"], "https://img.example/unknown.jpg")

    def test_artist_falls_back_to_latest_published_release_artwork(self):
        self.conn.execute("DELETE FROM artist_images WHERE artist_id=1")
        self.conn.execute(
            "INSERT INTO artwork_assets (id,source_url,rights_status) VALUES (3,'https://img.example/latest-release.jpg','licensed')"
        )
        self.conn.execute("INSERT INTO release_artworks VALUES (10,3,1,1)")
        artist = get_public_artist(self.conn, "artist-public")
        self.assertEqual(artist["image_url"], "https://img.example/latest-release.jpg")
        self.assertEqual(artist["fallback_image_url"], "https://img.example/latest-release.jpg")

    def test_private_or_unknown_artist_is_not_public(self):
        self.assertIsNone(get_public_artist(self.conn, "artist-private"))
        self.assertIsNone(get_public_artist(self.conn, "missing"))

    def test_public_release_listing_returns_only_verified_public_metadata(self):
        self.conn.execute(
            "INSERT INTO artwork_assets (id,source_url,rights_status) VALUES (3,'https://img.example/release-licensed.jpg','licensed')"
        )
        self.conn.execute("INSERT INTO release_artworks VALUES (10,3,1,1)")
        items = list_public_releases(self.conn, limit=16)
        self.assertEqual([item["public_id"] for item in items], ["release-public"])
        item = items[0]
        self.assertEqual(item["title"], "Первый релиз")
        self.assertEqual(item["artist_name"], "Станция Метро")
        self.assertEqual(item["artist_public_id"], "artist-public")
        self.assertEqual(item["artwork_url"], "https://img.example/release-licensed.jpg")
        self.assertEqual(item["track_count"], 1)
        self.assertNotIn("telegram_file_id", item)
        self.assertNotIn("audio_sources", item)
        self.assertNotIn("rights_status", item)

    def test_collection_artist_lookup_matches_public_names_and_aliases_only(self):
        self.conn.execute(
            "INSERT INTO artwork_assets (id,source_url,rights_status) VALUES (3,'https://img.example/release-cover.jpg','licensed')"
        )
        self.conn.execute("INSERT INTO release_artworks VALUES (10,3,1,1)")

        items = lookup_public_collection_artists(
            self.conn,
            names=["Станция Метро", "СМ", "Private Artist", "Missing Artist"],
            public_ids=["artist-public", "artist-private"],
        )

        self.assertEqual([item["public_id"] for item in items], ["artist-public"])
        artist = items[0]
        self.assertEqual(artist["matched_names"], ["Станция Метро", "СМ"])
        self.assertEqual(artist["matched_public_ids"], ["artist-public"])
        self.assertEqual(artist["image_url"], "https://img.example/licensed.jpg")
        self.assertEqual(len(artist["latest_releases"]), 1)

        release = artist["latest_releases"][0]
        self.assertEqual(release["public_id"], "release-public")
        self.assertEqual(release["artist_name"], "Станция Метро")
        self.assertEqual(release["artwork_url"], "https://img.example/release-cover.jpg")
        self.assertEqual(release["track_count"], 1)
        self.assertNotIn("telegram_file_id", repr(artist))
        self.assertNotIn("audio_sources", repr(artist))

    def test_collection_artist_lookup_ignores_private_artists(self):
        items = lookup_public_collection_artists(
            self.conn, public_ids=["artist-private"], releases_per_artist=99
        )
        self.assertEqual(items, [])

    def test_public_release_contains_ordered_public_tracks_and_artist_link(self):
        release = get_public_release(self.conn, "release-public")
        self.assertIsNotNone(release)
        self.assertEqual(release["title"], "Первый релиз")
        self.assertEqual(release["artwork_url"], None)
        self.assertEqual(release["artists"][0]["public_id"], "artist-public")
        self.assertEqual(release["tracks"][0]["public_id"], "track-public")
        self.assertEqual(release["tracks"][0]["track_number"], 1)
        self.assertEqual(release["external_links"][0]["provider"], "MusicBrainz")
        self.assertNotIn("PRIVATE_TELEGRAM_FILE_ID", repr(release))

    def test_private_release_and_private_track_are_not_returned(self):
        self.assertIsNone(get_public_release(self.conn, "release-private"))
        # A private track is never included in the published artist's track list.
        artist = get_public_artist(self.conn, "artist-public")
        self.assertEqual([x["public_id"] for x in artist["tracks"]], ["track-public"])


if __name__ == "__main__":
    unittest.main()
