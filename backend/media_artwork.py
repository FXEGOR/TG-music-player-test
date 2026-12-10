"""Extract embedded album art from supported audio containers via Mutagen.

Mutagen is an optional dependency so the player can keep working when it is
not installed; in that case callers can fall back to external cover search.
"""
from __future__ import annotations

import base64
import binascii
from io import BytesIO
from typing import Any, Dict, Iterable, Optional

try:
    from mutagen import File as MutagenFile
    from mutagen.flac import Picture as MutagenFlacPicture
except ImportError:  # pragma: no cover - deployment can install Mutagen separately
    MutagenFile = None
    MutagenFlacPicture = None


MAX_COVER_BYTES = 8 * 1024 * 1024


def image_type(data: bytes, mime_hint: str = "") -> Optional[Dict[str, str]]:
    """Accept raster image signatures only; never trust a tag's MIME value alone."""
    if not data or len(data) > MAX_COVER_BYTES:
        return None

    if data.startswith(b"\xff\xd8\xff"):
        return {"extension": "jpg", "mime_type": "image/jpeg"}
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {"extension": "png", "mime_type": "image/png"}
    if data.startswith((b"GIF87a", b"GIF89a")):
        return {"extension": "gif", "mime_type": "image/gif"}
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return {"extension": "webp", "mime_type": "image/webp"}
    if data.startswith(b"BM"):
        return {"extension": "bmp", "mime_type": "image/bmp"}

    # SVG and arbitrary data are deliberately rejected, even if a tag says image/*.
    return None


def _as_bytes(value: Any) -> Optional[bytes]:
    try:
        if isinstance(value, bytes):
            return value
        if isinstance(value, bytearray):
            return bytes(value)
        return bytes(value)
    except (TypeError, ValueError):
        return None


def _picture_candidate(data: Any, mime: str = "", picture_type: Any = 0):
    raw = _as_bytes(data)
    detected = image_type(raw or b"", mime)
    if not detected:
        return None
    try:
        rank = 0 if int(picture_type) == 3 else 1
    except (TypeError, ValueError):
        rank = 1
    return (rank, raw, detected["mime_type"], detected["extension"])


def extract_embedded_cover(audio_bytes: bytes) -> Optional[Dict[str, Any]]:
    """Return {'data', 'mime_type', 'extension'} for the best embedded picture."""
    if not audio_bytes or MutagenFile is None:
        return None

    try:
        audio = MutagenFile(BytesIO(audio_bytes), easy=False)
        if audio is None:
            return None

        candidates = []
        pictures = getattr(audio, "pictures", None) or []
        for picture in pictures:
            candidate = _picture_candidate(
                getattr(picture, "data", None),
                getattr(picture, "mime", ""),
                getattr(picture, "type", 0),
            )
            if candidate:
                candidates.append(candidate)

        tags = getattr(audio, "tags", None)
        if tags:
            try:
                tag_items = list(tags.items())
            except Exception:
                tag_items = []

            for key, value in tag_items:
                key_text = str(key).casefold()
                frame_values = value if isinstance(value, (list, tuple)) else [value]

                # MP3 / ID3 APIC frames. Mutagen keys usually look like "APIC:cover".
                if str(key).upper().startswith("APIC"):
                    for frame in frame_values:
                        candidate = _picture_candidate(
                            getattr(frame, "data", None),
                            getattr(frame, "mime", ""),
                            getattr(frame, "type", 0),
                        )
                        if candidate:
                            candidates.append(candidate)
                    continue

                # MP4/M4A atom: covr stores MP4Cover byte values.
                if key_text == "covr":
                    for cover in frame_values:
                        candidate = _picture_candidate(
                            cover,
                            getattr(cover, "mime", "") or getattr(cover, "imageformat", ""),
                            3,
                        )
                        if candidate:
                            candidates.append(candidate)
                    continue

                # Ogg Vorbis / Opus may store a FLAC picture block as base64.
                if key_text == "metadata_block_picture":
                    for encoded in frame_values:
                        try:
                            encoded_text = encoded.decode("ascii") if isinstance(encoded, bytes) else str(encoded)
                            block = base64.b64decode(encoded_text, validate=True)
                            if MutagenFlacPicture is not None:
                                picture = MutagenFlacPicture(block)
                                candidate = _picture_candidate(
                                    picture.data, picture.mime, picture.type
                                )
                                if candidate:
                                    candidates.append(candidate)
                        except (UnicodeError, ValueError, binascii.Error, TypeError):
                            continue
                    continue

                # Older Vorbis comments sometimes use COVERART + COVERARTMIME.
                if key_text == "coverart":
                    mime_value = tags.get("coverartmime", "")
                    if isinstance(mime_value, (list, tuple)):
                        mime_value = mime_value[0] if mime_value else ""
                    for encoded in frame_values:
                        try:
                            encoded_text = encoded.decode("ascii") if isinstance(encoded, bytes) else str(encoded)
                            image_data = base64.b64decode(encoded_text, validate=True)
                        except (UnicodeError, ValueError, binascii.Error, TypeError):
                            continue
                        candidate = _picture_candidate(image_data, str(mime_value or ""), 3)
                        if candidate:
                            candidates.append(candidate)

        if not candidates:
            return None

        # Prefer the declared front cover, then the first valid supported raster image.
        candidates.sort(key=lambda item: item[0])
        _, data, mime_type, extension = candidates[0]
        return {"data": data, "mime_type": mime_type, "extension": extension}
    except Exception:
        # Damaged tags or unusual container metadata must not break playback.
        return None
