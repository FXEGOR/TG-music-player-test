"""Tests for the deterministic popular-artist seed manifest and matching rules."""
import unittest

from backend.catalog_popular_artists import _load_seed_artists, _unique_exact_match


class PopularArtistSeedTests(unittest.TestCase):
    def test_seed_manifest_has_unique_names_and_stable_featured_order(self):
        artists = _load_seed_artists()
        self.assertEqual(len(artists), 50)
        self.assertEqual(
            [item["featured_order"] for item in artists],
            list(range(1, 51)),
        )
        names = [item["name"].casefold() for item in artists]
        self.assertEqual(len(names), len(set(names)))

    def test_provider_match_requires_one_exact_name(self):
        match, status = _unique_exact_match(
            [
                {"id": "artist-1", "name": "The Artist"},
                {"id": "artist-2", "name": "The Artist Remix"},
            ],
            expected_name="The Artist",
            name_key="name",
            id_key="id",
        )
        self.assertEqual(status, "matched")
        self.assertEqual(match["id"], "artist-1")

    def test_ambiguous_exact_provider_matches_are_rejected(self):
        match, status = _unique_exact_match(
            [
                {"id": "artist-1", "name": "The Artist"},
                {"id": "artist-2", "name": "The Artist"},
            ],
            expected_name="The Artist",
            name_key="name",
            id_key="id",
        )
        self.assertIsNone(match)
        self.assertEqual(status, "ambiguous")


if __name__ == "__main__":
    unittest.main()
