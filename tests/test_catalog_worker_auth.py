import unittest

from backend.catalog_worker_auth import worker_token_is_valid


class CatalogWorkerAuthTests(unittest.TestCase):
    def test_accepts_matching_bearer_token(self):
        self.assertTrue(worker_token_is_valid("Bearer abc123", "abc123"))

    def test_bearer_scheme_is_case_insensitive(self):
        self.assertTrue(worker_token_is_valid("bearer abc123", "abc123"))

    def test_rejects_wrong_or_missing_credentials(self):
        self.assertFalse(worker_token_is_valid("Bearer wrong", "abc123"))
        self.assertFalse(worker_token_is_valid("", "abc123"))
        self.assertFalse(worker_token_is_valid("Basic abc123", "abc123"))
        self.assertFalse(worker_token_is_valid("Bearer ", "abc123"))

    def test_disabled_when_expected_token_is_not_configured(self):
        self.assertFalse(worker_token_is_valid("Bearer abc123", ""))
        self.assertFalse(worker_token_is_valid("Bearer abc123", None))


if __name__ == "__main__":
    unittest.main()
