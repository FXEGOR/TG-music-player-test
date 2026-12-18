"""Tests for the deterministic popular-artist seed manifest and matching rules."""
import unittest

from unittest.mock import patch

from backend.catalog_popular_artists import (
    _load_seed_artists,
    _unique_exact_match,
    seed_popular_artists_batch,
)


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

    def test_each_artist_batch_item_commits_before_next_provider_lookup(self):
        import sqlite3

        connection = sqlite3.connect(":memory:")
        connection.execute("CREATE TABLE seeded(name TEXT PRIMARY KEY)")
        connection.commit()
        calls = []

        def fake_process(conn, seed, *, session, proxies):
            calls.append(conn.in_transaction)
            conn.execute("INSERT INTO seeded(name) VALUES (?)", (seed["name"],))
            return {"name": seed["name"], "status": "created"}

        seeds = [
            {"name": "Artist One", "featured_order": 1, "source": "test"},
            {"name": "Artist Two", "featured_order": 2, "source": "test"},
        ]
        try:
            with patch("backend.catalog_popular_artists._load_seed_artists", return_value=seeds), \
                 patch("backend.catalog_popular_artists._process_seed_artist", side_effect=fake_process):
                result = seed_popular_artists_batch(
                    connection, offset=0, limit=2, session=object()
                )

            self.assertEqual(calls, [False, False])
            self.assertEqual(result["created"], 2)
            self.assertEqual(
                connection.execute("SELECT name FROM seeded ORDER BY name").fetchall(),
                [("Artist One",), ("Artist Two",)],
            )
        finally:
            connection.close()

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
