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


def _first_tag_value(tags, *keys: str) -> Optional[str]:
    """Return a short, clean text value from Mutagen's easy tag mapping."""
    if tags is None:
        return None
    for key in keys:
        try:
            value = tags.get(key)
        except (AttributeError, TypeError):
            return None
        if isinstance(value, (list, tuple)):
            value = next((item for item in value if item not in (None, "")), None)
        if value is None:
            continue
        if isinstance(value, bytes):
            try:
                value = value.decode("utf-8", errors="replace")
            except Exception:
                continue
        text = " ".join(str(value).replace("\x00", " ").split()).strip()
        if text:
            return text[:500]
    return None


def _tag_number_pair(value: Optional[str]) -> Dict[str, Optional[int]]:
    """Parse common 'track/total' and 'disc/total' tag formats."""
    import re

    if not value:
        return {"number": None, "total": None}
    match = re.match(r"^\s*(\d+)(?:\s*[/\\]\s*(\d+))?", str(value))
    if not match:
        return {"number": None, "total": None}
    try:
        number = int(match.group(1))
        total = int(match.group(2)) if match.group(2) else None
    except (TypeError, ValueError, OverflowError):
        return {"number": None, "total": None}
    return {
        "number": number if number > 0 else None,
        "total": total if total and total > 0 else None,
    }


def extract_audio_metadata(audio_bytes: bytes) -> Optional[Dict[str, Any]]:
    """Extract canonical catalogue candidates from embedded audio tags.

    This reads metadata only; it does not create catalogue records, publish
    audio files, or change any owner's personal media rows. Callers can use the
    result to enqueue a conservative catalogue indexing job.
    """
    if not audio_bytes or MutagenFile is None:
        return None

    try:
        audio = MutagenFile(BytesIO(audio_bytes), easy=True)
        if audio is None:
            return None

        tags = getattr(audio, "tags", None)
        info = getattr(audio, "info", None)

        title = _first_tag_value(tags, "title")
        artist = _first_tag_value(tags, "artist", "artists", "performer")
        album_artist = _first_tag_value(
            tags, "albumartist", "album_artist", "album artists", "band"
        )
        album = _first_tag_value(tags, "album")
        date = _first_tag_value(tags, "date", "originaldate", "year")
        genre_values = []
        if tags is not None:
            for key in ("genre", "genres"):
                try:
                    raw = tags.get(key)
                except (AttributeError, TypeError):
                    raw = None
                if raw is None:
                    continue
                candidates = raw if isinstance(raw, (list, tuple)) else [raw]
                for candidate in candidates:
                    value = _first_tag_value({key: candidate}, key)
                    if value and value not in genre_values:
                        genre_values.append(value[:100])
        track = _tag_number_pair(_first_tag_value(tags, "tracknumber", "track"))
        disc = _tag_number_pair(_first_tag_value(tags, "discnumber", "disc"))
        isrc = _first_tag_value(tags, "isrc")
        label = _first_tag_value(tags, "organization", "label", "publisher")
        composer = _first_tag_value(tags, "composer")
        comment = _first_tag_value(tags, "comment", "description")

        date_year = None
        if date:
            import re
            match = re.search(r"(?<!\d)(\d{4})(?!\d)", date)
            if match:
                try:
                    date_year = int(match.group(1))
                except ValueError:
                    date_year = None

        duration_ms = None
        bitrate_kbps = None
        sample_rate_hz = None
        try:
            length = float(getattr(info, "length", 0) or 0)
            if length > 0:
                duration_ms = int(round(length * 1000))
        except (TypeError, ValueError, OverflowError):
            pass
        try:
            bitrate = int(getattr(info, "bitrate", 0) or 0)
            if bitrate > 0:
                bitrate_kbps = int(round(bitrate / 1000))
        except (TypeError, ValueError, OverflowError):
            pass
        try:
            sample_rate = int(getattr(info, "sample_rate", 0) or 0)
            if sample_rate > 0:
                sample_rate_hz = sample_rate
        except (TypeError, ValueError, OverflowError):
            pass

        result = {
            "title": title,
            "artist": artist,
            "album_artist": album_artist,
            "primary_artist": album_artist or artist,
            "album": album,
            "date": date,
            "year": date_year,
            "genres": genre_values[:8],
            "track_number": track["number"],
            "track_total": track["total"],
            "disc_number": disc["number"],
            "disc_total": disc["total"],
            "isrc": isrc,
            "label": label,
            "composer": composer,
            "comment": comment,
            "duration_ms": duration_ms,
            "bitrate_kbps": bitrate_kbps,
            "sample_rate_hz": sample_rate_hz,
            "file_size_bytes": len(audio_bytes),
        }

        # Do not let an empty/untagged file masquerade as a catalogue candidate.
        if not any(result.get(key) for key in ("title", "artist", "album", "album_artist")):
            return None
        return result
    except Exception:
        # Damaged or unusual metadata must not interrupt playback or intake.
        return None
