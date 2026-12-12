"""Conservative matching tests for Apple/iTunes and MusicBrainz metadata."""
import unittest

from backend.catalog_metadata_providers import (
    _choose_itunes_track,
    _choose_musicbrainz_artist_credit,
    _choose_musicbrainz_recording,
)


class CatalogMetadataProviderMatchTests(unittest.TestCase):
    def setUp(self):
        self.metadata = {
            "title": "Ne Naprasno",
            "artist": "Soft Blade",
            "album_artist": "Soft Blade",
            "album": "Test Album",
            "duration_ms": 218000,
        }

    def test_itunes_match_requires_exact_title_artist_album_and_close_duration(self):
        results = [{
            "wrapperType": "track",
            "trackId": 10,
            "collectionId": 20,
            "trackName": "Ne Naprasno",
            "artistName": "Soft Blade",
            "collectionName": "Test Album",
            "trackTimeMillis": 218500,
        }]
        self.assertEqual(
            _choose_itunes_track(results, self.metadata)["trackId"], 10
        )

        wrong_artist = dict(self.metadata, artist="Someone Else")
        self.assertIsNone(_choose_itunes_track(results, wrong_artist))

        wrong_album = dict(self.metadata, album="Different Album")
        self.assertIsNone(_choose_itunes_track(results, wrong_album))

        wrong_duration = [{
            **results[0],
            "trackTimeMillis": 250000,
        }]
        self.assertIsNone(_choose_itunes_track(wrong_duration, self.metadata))

    def test_musicbrainz_artist_credit_returns_only_the_exact_artist_id(self):
        credits = [
            {"name": "Guest Artist", "artist": {"id": "guest-id", "name": "Guest Artist"}},
            {"name": "Soft Blade", "artist": {"id": "soft-blade-id", "name": "Soft Blade"}},
        ]
        match = _choose_musicbrainz_artist_credit(credits, "Soft Blade")
        self.assertEqual(match, {"id": "soft-blade-id", "name": "Soft Blade"})
        self.assertIsNone(_choose_musicbrainz_artist_credit(credits, "Unknown Artist"))
        self.assertIsNone(_choose_musicbrainz_artist_credit([
            {"name": "Soft Blade", "artist": {"id": "one", "name": "Soft Blade"}},
            {"name": "Soft Blade", "artist": {"id": "two", "name": "Soft Blade"}},
        ], "Soft Blade"))

    def test_musicbrainz_match_requires_strong_recording_and_same_release(self):
        payload = {
            "recordings": [{
                "id": "recording-id",
                "title": "Ne Naprasno",
                "score": 98,
                "length": 218500,
                "artist-credit": [{"name": "Soft Blade"}],
                "releases": [{"id": "release-id", "title": "Test Album"}],
            }]
        }
        match = _choose_musicbrainz_recording(
            payload, self.metadata, "Test Album"
        )
        self.assertEqual(match["recording"]["id"], "recording-id")
        self.assertEqual(match["release"]["id"], "release-id")

        different_album = _choose_musicbrainz_recording(
            payload, self.metadata, "Different Album"
        )
        self.assertEqual(different_album["recording"]["id"], "recording-id")
        self.assertIsNone(different_album["release"])

        weak_payload = {
            "recordings": [{
                **payload["recordings"][0],
                "score": 70,
            }]
        }
        self.assertIsNone(_choose_musicbrainz_recording(
            weak_payload, self.metadata, "Test Album"
        ))


if __name__ == "__main__":
    unittest.main()
