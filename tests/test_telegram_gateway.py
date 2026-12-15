"""Tests for routing Telegram file downloads through the Cloudflare gateway."""
import unittest

from backend.telegram_gateway import route_telegram_file_request


class TelegramGatewayFileRoutingTests(unittest.TestCase):
    def setUp(self):
        self.options = {
            "bot_token": "123456:bot-secret",
            "gateway_url": "https://gateway.example.workers.dev/",
            "gateway_secret": "gateway-secret",
        }

    def test_rewrites_telegram_file_url_and_removes_bot_token(self):
        url, headers = route_telegram_file_request(
            "https://api.telegram.org/file/bot123456:bot-secret/music/track.mp3",
            {"Range": "bytes=0-99"},
            **self.options
        )
        self.assertEqual(
            url,
            "https://gateway.example.workers.dev/file/music/track.mp3",
        )
        self.assertNotIn("bot-secret", url)
        self.assertEqual(headers["Authorization"], "Bearer gateway-secret")
        self.assertEqual(headers["Range"], "bytes=0-99")

    def test_encodes_spaces_in_file_path(self):
        url, _ = route_telegram_file_request(
            "https://api.telegram.org/file/bot123456:bot-secret/music/my%20track.mp3",
            **self.options
        )
        self.assertEqual(
            url,
            "https://gateway.example.workers.dev/file/music/my%20track.mp3",
        )

    def test_already_routed_gateway_url_is_unchanged(self):
        original = "https://gateway.example.workers.dev/file/music/track.mp3"
        url, headers = route_telegram_file_request(
            original,
            {"Authorization": "Bearer existing"},
            **self.options
        )
        self.assertEqual(url, original)
        self.assertEqual(headers["Authorization"], "Bearer existing")

    def test_unrelated_host_is_unchanged(self):
        original = "https://example.com/file/bot123456:bot-secret/music/track.mp3"
        url, headers = route_telegram_file_request(original, **self.options)
        self.assertEqual(url, original)
        self.assertNotIn("Authorization", headers)

    def test_gateway_disabled_inputs_are_left_unchanged(self):
        original = "https://api.telegram.org/file/bot123456:bot-secret/music/track.mp3"
        options = dict(self.options)
        options["gateway_secret"] = ""
        url, headers = route_telegram_file_request(original, **options)
        self.assertEqual(url, original)
        self.assertNotIn("Authorization", headers)


if __name__ == "__main__":
    unittest.main()
