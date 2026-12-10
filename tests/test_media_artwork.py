"""Tests for safe embedded audio artwork extraction."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend import media_artwork


class EmbeddedArtworkTests(unittest.TestCase):
    def test_prefers_front_cover_over_back_cover(self):
        front = b"\xff\xd8\xfffront"
        back = b"\xff\xd8\xffback"
        audio = SimpleNamespace(tags={
            "APIC:back": SimpleNamespace(data=back, mime="image/jpeg", type=4),
            "APIC:front": SimpleNamespace(data=front, mime="image/jpeg", type=3),
        }, pictures=[])

        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            result = media_artwork.extract_embedded_cover(b"fake audio")

        self.assertIsNotNone(result)
        self.assertEqual(result["data"], front)
        self.assertEqual(result["mime_type"], "image/jpeg")
        self.assertEqual(result["extension"], "jpg")

    def test_rejects_non_raster_payload_even_when_tag_claims_image(self):
        audio = SimpleNamespace(tags={
            "APIC:cover": SimpleNamespace(
                data=b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
                mime="image/svg+xml",
                type=3,
            )
        }, pictures=[])

        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            result = media_artwork.extract_embedded_cover(b"fake audio")

        self.assertIsNone(result)

    def test_rejects_oversized_cover(self):
        payload = b"\xff\xd8\xff" + (b"x" * (media_artwork.MAX_COVER_BYTES + 1))
        audio = SimpleNamespace(tags={
            "APIC:cover": SimpleNamespace(data=payload, mime="image/jpeg", type=3)
        }, pictures=[])

        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            result = media_artwork.extract_embedded_cover(b"fake audio")

        self.assertIsNone(result)

    def test_gracefully_skips_when_mutagen_is_not_installed(self):
        with patch.object(media_artwork, "MutagenFile", None):
            self.assertIsNone(media_artwork.extract_embedded_cover(b"fake audio"))

    def test_supports_flac_picture_objects(self):
        cover = b"\x89PNG\r\n\x1a\npicture"
        picture = SimpleNamespace(data=cover, mime="image/png", type=3)
        audio = SimpleNamespace(tags=None, pictures=[picture])

        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            result = media_artwork.extract_embedded_cover(b"fake audio")

        self.assertEqual(result["data"], cover)
        self.assertEqual(result["mime_type"], "image/png")
        self.assertEqual(result["extension"], "png")


if __name__ == "__main__":
    unittest.main()
