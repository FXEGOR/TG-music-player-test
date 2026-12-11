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

    def test_extracts_common_audio_tags_and_technical_metadata(self):
        audio = SimpleNamespace(
            tags={
                "title": ["Вечный двигатель"],
                "artist": ["Oxxxymiron"],
                "albumartist": ["Oxxxymiron"],
                "album": ["Красота и уродство"],
                "date": ["2021-12-01"],
                "genre": ["Хип-хоп", "Rap"],
                "tracknumber": ["03/14"],
                "discnumber": ["1/2"],
                "isrc": ["QZXXX2100001"],
                "organization": ["Booking Machine"],
            },
            info=SimpleNamespace(length=183.456, bitrate=320000, sample_rate=44100),
        )

        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            result = media_artwork.extract_audio_metadata(b"fake audio bytes")

        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Вечный двигатель")
        self.assertEqual(result["artist"], "Oxxxymiron")
        self.assertEqual(result["album_artist"], "Oxxxymiron")
        self.assertEqual(result["primary_artist"], "Oxxxymiron")
        self.assertEqual(result["album"], "Красота и уродство")
        self.assertEqual(result["year"], 2021)
        self.assertEqual(result["genres"], ["Хип-хоп", "Rap"])
        self.assertEqual(result["track_number"], 3)
        self.assertEqual(result["track_total"], 14)
        self.assertEqual(result["disc_number"], 1)
        self.assertEqual(result["disc_total"], 2)
        self.assertEqual(result["isrc"], "QZXXX2100001")
        self.assertEqual(result["duration_ms"], 183456)
        self.assertEqual(result["bitrate_kbps"], 320)
        self.assertEqual(result["sample_rate_hz"], 44100)
        self.assertEqual(result["file_size_bytes"], len(b"fake audio bytes"))

    def test_uses_artist_when_album_artist_is_missing(self):
        audio = SimpleNamespace(
            tags={"title": ["Track"], "artist": ["Artist"]},
            info=SimpleNamespace(length=0, bitrate=0, sample_rate=0),
        )
        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            result = media_artwork.extract_audio_metadata(b"audio")
        self.assertEqual(result["primary_artist"], "Artist")
        self.assertIsNone(result["album"])

    def test_ignores_empty_or_untagged_files(self):
        audio = SimpleNamespace(tags={}, info=SimpleNamespace(length=0))
        with patch.object(media_artwork, "MutagenFile", return_value=audio):
            self.assertIsNone(media_artwork.extract_audio_metadata(b"audio"))

    def test_gracefully_skips_metadata_when_mutagen_is_missing(self):
        with patch.object(media_artwork, "MutagenFile", None):
            self.assertIsNone(media_artwork.extract_audio_metadata(b"audio"))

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
