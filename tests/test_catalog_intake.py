"""Tests for conservative incoming-media duplicate suggestions."""
import unittest

from backend.catalog_intake import find_catalog_matches, normalize_catalog_match_text


class CatalogIntakeMatchTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [
            {
                "public_id": "track-exact",
                "title": "Midnight Run",
                "primary_artist": "Nova",
                "artist_names": "Nova",
            },
            {
                "public_id": "track-extended",
                "title": "Midnight Run Extended Remix Version",
                "primary_artist": "Nova",
                "artist_names": "Nova, DJ North",
            },
            {
                "public_id": "track-other-artist",
                "title": "Midnight Run",
                "primary_artist": "Other Singer",
                "artist_names": "Other Singer",
            },
        ]

    def test_exact_title_and_primary_artist_are_suggested_first(self):
        matches = find_catalog_matches("Midnight Run.mp3", "Nova", self.catalog)
        self.assertTrue(matches)
        self.assertEqual(matches[0]["public_id"], "track-exact")
        self.assertEqual(matches[0]["match_type"], "exact")

    def test_similar_title_with_same_artist_is_only_a_possible_match(self):
        matches = find_catalog_matches(
            "Midnight Run Extended Remix",
            "Nova",
            [self.catalog[1]],
        )
        self.assertTrue(matches)
        self.assertEqual(matches[0]["public_id"], "track-extended")
        self.assertEqual(matches[0]["match_type"], "possible")

    def test_different_primary_artist_is_not_suggested(self):
        matches = find_catalog_matches("Midnight Run", "Nova", self.catalog)
        ids = {item["public_id"] for item in matches}
        self.assertNotIn("track-other-artist", ids)

    def test_unknown_telegram_artist_never_produces_an_exact_match(self):
        matches = find_catalog_matches("Midnight Run", "Telegram", self.catalog)
        self.assertTrue(matches)
        self.assertTrue(all(item["match_type"] == "possible" for item in matches))

    def test_normalization_strips_extension_and_punctuation_for_comparison(self):
        self.assertEqual(
            normalize_catalog_match_text("  MIDNIGHT-RUN.MP3  "),
            "midnight run",
        )

    def test_result_limit_is_respected(self):
        matches = find_catalog_matches("Midnight Run", "Nova", self.catalog, limit=1)
        self.assertEqual(len(matches), 1)


if __name__ == "__main__":
    unittest.main()
