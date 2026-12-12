import tempfile
import unittest
from pathlib import Path

from backend.catalog_db import connect_catalog_db, initialize_catalog_db
from backend.catalog_index_builder import build_catalog_entities_from_metadata
from backend.catalog_index_queue import complete_catalog_index_job, enqueue_catalog_media
from backend.catalog_public_entities import get_public_artist


class CatalogIndexBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "catalog.db"
        initialize_catalog_db(self.db_path)

    def tearDown(self):
        self.temp.cleanup()

    def _index(self, media_id, metadata):
        with connect_catalog_db(self.db_path) as conn:
            enqueue_catalog_media(conn, media_id)
            conn.commit()
            complete_catalog_index_job(conn, media_id, metadata)
            return build_catalog_entities_from_metadata(conn, media_id, metadata)

    def test_creates_private_artist_album_track_and_personal_audio_source(self):
        metadata = {
            "title": "Track One",
            "artist": "Test Artist",
            "album_artist": "Test Artist",
            "album": "Test Album",
            "year": "2024",
            "genre": "Hip-Hop",
            "track_number": 1,
            "disc_number": 1,
            "duration_ms": 190000,
            "file_size_bytes": 6000000,
            "bitrate_kbps": 256,
            "sample_rate_hz": 44100,
            "index_confidence": 1.0,
        }
        result = self._index(100, metadata)
        self.assertEqual(result["status"], "created")
        with connect_catalog_db(self.db_path) as conn:
            artist = conn.execute("SELECT * FROM artists").fetchone()
            release = conn.execute("SELECT * FROM releases").fetchone()
            track = conn.execute("SELECT * FROM tracks").fetchone()
            source = conn.execute("SELECT * FROM audio_sources").fetchone()
            self.assertEqual(artist["name"], "Test Artist")
            self.assertEqual(artist["visibility_status"], "private")
            self.assertEqual(release["title"], "Test Album")
            self.assertEqual(release["visibility_status"], "private")
            self.assertEqual(track["title"], "Track One")
            self.assertEqual(track["visibility_status"], "private")
            self.assertEqual(source["external_source_id"], "fx-tg-media:100")
            self.assertEqual(source["rights_status"], "personal")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM track_genres").fetchone()[0], 1)

    def test_reuses_exact_entities_and_does_not_duplicate_source(self):
        metadata = {
            "title": "Track One", "artist": "Test Artist", "album_artist": "Test Artist",
            "album": "Test Album", "year": "2024", "track_number": 1,
            "disc_number": 1, "duration_ms": 190000, "index_confidence": 1.0,
        }
        first = self._index(100, metadata)
        second = self._index(101, metadata)
        self.assertEqual(first["artist_public_id"], second["artist_public_id"])
        self.assertEqual(first["release_public_id"], second["release_public_id"])
        self.assertEqual(first["track_public_id"], second["track_public_id"])
        with connect_catalog_db(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM releases").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM tracks").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM audio_sources").fetchone()[0], 2)

    def test_confirmed_apple_artwork_is_attached_but_not_publicly_cleared(self):
        metadata = {
            "title": "Track One",
            "artist": "Test Artist",
            "album_artist": "Test Artist",
            "album": "Test Album",
            "year": "2024",
            "track_number": 1,
            "disc_number": 1,
            "duration_ms": 190000,
            "index_confidence": 1.0,
            "provider_enrichment": {
                "status": "confirmed",
                "provider_verified": True,
                "apple": {
                    "collection_id": "apple-album-123",
                    "collection_name": "Test Album",
                    "collection_url": "https://music.apple.com/us/album/test-album/123",
                    "artwork_url": "https://is1-ssl.mzstatic.com/image/thumb/Music/test/100x100bb.jpg",
                },
                "musicbrainz": {
                    "release_id": "musicbrainz-release-123",
                    "release_title": "Test Album",
                    "release_url": "https://musicbrainz.org/release/musicbrainz-release-123",
                },
            },
        }
        self._index(100, metadata)

        with connect_catalog_db(self.db_path) as conn:
            artwork = conn.execute(
                "SELECT * FROM artwork_assets WHERE provider='Apple iTunes'"
            ).fetchone()
            self.assertIsNotNone(artwork)
            self.assertIn("600x600bb", artwork["source_url"])
            self.assertEqual(artwork["rights_status"], "not_cleared")
            self.assertIsNotNone(conn.execute(
                """SELECT 1 FROM release_artworks ra
                     JOIN releases r ON r.id=ra.release_id
                    WHERE ra.artwork_id=? AND r.title='Test Album'""",
                (artwork["id"],),
            ).fetchone())
            self.assertIsNotNone(conn.execute(
                """SELECT 1 FROM track_artworks ta
                     JOIN tracks t ON t.id=ta.track_id
                    WHERE ta.artwork_id=? AND t.title='Track One'""",
                (artwork["id"],),
            ).fetchone())
            links = conn.execute(
                """SELECT provider, external_url, match_status
                     FROM release_external_ids
                    ORDER BY provider"""
            ).fetchall()
            self.assertEqual(len(links), 2)
            self.assertEqual(
                {row["provider"] for row in links},
                {"Apple Music", "MusicBrainz"},
            )
            self.assertTrue(all(row["match_status"] == "confirmed" for row in links))

    def test_cross_provider_confirmed_artist_is_public_but_audio_and_release_stay_private(self):
        metadata = {
            "title": "Track One",
            "artist": "Test Artist",
            "album_artist": "Test Artist",
            "album": "Test Album",
            "year": "2024",
            "track_number": 1,
            "disc_number": 1,
            "duration_ms": 190000,
            "index_confidence": 1.0,
            "provider_enrichment": {
                "artist_profile_verified": True,
                "artist_profile": {
                    "musicbrainz_id": "musicbrainz-artist-123",
                    "musicbrainz_url": "https://musicbrainz.org/artist/musicbrainz-artist-123",
                    "name": "Test Artist",
                    "sort_name": "Artist, Test",
                    "type": "Group",
                    "country_code": "GB",
                    "begin_date": "2010",
                    "disambiguation": "Independent music project",
                    "aliases": [{"name": "Test A", "locale": "en", "type": "Artist name"}],
                    "genres": [{"name": "Indie Rock", "count": 60}, {"name": "Alternative", "count": 20}],
                    "links": [{"type": "official homepage", "url": "https://artist.example/"}],
                },
                "apple": {
                    "artist_id": "apple-artist-456",
                    "artist_name": "Test Artist",
                    "artist_url": "https://music.apple.com/gb/artist/test-artist/456",
                },
            },
        }
        self._index(100, metadata)

        with connect_catalog_db(self.db_path) as conn:
            artist = conn.execute("SELECT * FROM artists").fetchone()
            track = conn.execute("SELECT * FROM tracks").fetchone()
            release = conn.execute("SELECT * FROM releases").fetchone()
            source = conn.execute("SELECT * FROM audio_sources").fetchone()
            self.assertEqual(artist["verification_status"], "verified")
            self.assertEqual(artist["visibility_status"], "public")
            self.assertEqual(artist["artist_type"], "group")
            self.assertEqual(artist["country_code"], "GB")
            self.assertEqual(artist["begin_date"], "2010")
            self.assertEqual(track["verification_status"], "needs_review")
            self.assertEqual(track["visibility_status"], "private")
            self.assertEqual(release["verification_status"], "needs_review")
            self.assertEqual(release["visibility_status"], "private")
            self.assertEqual(source["rights_status"], "personal")

            artist_id = int(artist["id"])
            external = conn.execute(
                "SELECT provider, match_status FROM artist_external_ids WHERE artist_id=?",
                (artist_id,),
            ).fetchall()
            self.assertEqual(
                {row["provider"] for row in external},
                {"MusicBrainz", "Apple Music", "MusicBrainz · official homepage"},
            )
            self.assertTrue(all(row["match_status"] == "confirmed" for row in external))
            aliases = conn.execute(
                "SELECT alias FROM artist_aliases WHERE artist_id=?", (artist_id,)
            ).fetchall()
            self.assertEqual([row["alias"] for row in aliases], ["Test A"])
            genres = conn.execute(
                """SELECT g.name, ag.is_primary FROM artist_genres ag
                   JOIN genres g ON g.id=ag.genre_id WHERE ag.artist_id=?
                   ORDER BY ag.is_primary DESC, g.name""",
                (artist_id,),
            ).fetchall()
            self.assertEqual(len(genres), 2)
            self.assertEqual(genres[0]["name"], "Indie Rock")
            self.assertEqual(genres[0]["is_primary"], 1)

            public_artist = get_public_artist(conn, artist["public_id"])
            self.assertIsNotNone(public_artist)
            self.assertEqual(
                [item["name"] for item in public_artist["genres"]],
                ["Indie Rock", "Alternative"],
            )

    def test_artist_profile_is_not_promoted_without_cross_provider_confirmation(self):
        metadata = {
            "title": "Track One",
            "artist": "Unconfirmed Artist",
            "album_artist": "Unconfirmed Artist",
            "index_confidence": 1.0,
            "provider_enrichment": {
                "artist_profile_verified": False,
                "artist_profile": {
                    "musicbrainz_id": "unverified-id",
                    "name": "Unconfirmed Artist",
                },
                "apple": {
                    "artist_id": "apple-unverified-id",
                    "artist_name": "Unconfirmed Artist",
                },
            },
        }
        self._index(100, metadata)
        with connect_catalog_db(self.db_path) as conn:
            artist = conn.execute("SELECT * FROM artists").fetchone()
            self.assertEqual(artist["verification_status"], "needs_review")
            self.assertEqual(artist["visibility_status"], "private")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM artist_external_ids").fetchone()[0], 0)

    def test_ambiguous_artist_is_not_merged_or_published(self):
        metadata = {
            "title": "Track One", "artist": "Same Name", "album_artist": "Same Name",
            "album": "Test Album", "index_confidence": 1.0,
        }
        with connect_catalog_db(self.db_path) as conn:
            conn.execute("INSERT INTO artists(public_id,name) VALUES ('a1','Same Name')")
            conn.execute("INSERT INTO artists(public_id,name) VALUES ('a2','Same Name')")
            conn.commit()
            enqueue_catalog_media(conn, 100)
            conn.commit()
            complete_catalog_index_job(conn, 100, metadata)
            result = build_catalog_entities_from_metadata(conn, 100, metadata)
        self.assertEqual(result["status"], "needs_review")
        with connect_catalog_db(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM artists").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM releases").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
