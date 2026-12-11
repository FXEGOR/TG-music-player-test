import unittest
from unittest.mock import patch

from backend import catalog_indexer as indexer


class CatalogIndexerTests(unittest.TestCase):
    def test_normalize_unicode_and_punctuation(self):
        self.assertEqual(indexer.normalize_tag_text("Ёлка — LIVE!"), "ёлка live")

    def test_release_groups_by_album_artist_and_album(self):
        records = [
            {"title": "Track 2", "artist": "Guest", "album_artist": "Main Artist",
             "album": "Record", "track_number": 2, "disc_number": 1,
             "year": "2024", "index_confidence": 1.0},
            {"title": "Track 1", "artist": "Main Artist", "album_artist": "Main Artist",
             "album": "Record", "track_number": 1, "disc_number": 1,
             "year": "2024", "index_confidence": 0.75},
            {"title": "Loose track", "artist": "Main Artist", "album_artist": "Main Artist",
             "album": "", "track_number": 1, "index_confidence": 0.5},
        ]
        groups = indexer.group_release_candidates(records)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["artist"], "Main Artist")
        self.assertEqual(groups[0]["title"], "Record")
        self.assertEqual([x["title"] for x in groups[0]["tracks"]], ["Track 1", "Track 2"])
        self.assertEqual(groups[0]["track_count"], 2)

    def test_rejects_empty_and_oversized_files_before_mutagen(self):
        with self.assertRaises(ValueError):
            indexer.extract_audio_metadata(b"")
        with self.assertRaises(ValueError):
            indexer.extract_audio_metadata(b"x" * (indexer.MAX_INDEX_AUDIO_BYTES + 1))


if __name__ == "__main__":
    unittest.main()
