"""Metadata extraction and deterministic grouping for the FX library indexer.

The first indexing stage is deliberately read-only: it turns audio tags into
normalized metadata candidates. Persistence/publication is handled separately
so imperfect tags never silently overwrite curated catalog records.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from io import BytesIO
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    from mutagen import File as MutagenFile
except ImportError:  # Mutagen is optional on deployments without tag scanning.
    MutagenFile = None


MAX_INDEX_AUDIO_BYTES = 20 * 1024 * 1024
_UNKNOWN = {"", "unknown", "unknown artist", "неизвестен", "неизвестно",
            "без исполнителя", "various artists", "n/a", "none", "null", "-"}


def _first(tags: Any, *keys: str) -> str:
    if not tags:
        return ""
    for key in keys:
        try:
            value = tags.get(key)
        except AttributeError:
            value = None
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        # Mutagen ID3 text frames and a few MP4 atoms expose .text.
        value = getattr(value, "text", value)
        if isinstance(value, (list, tuple)):
            value = value[0] if value else ""
        text = str(value or "").strip().strip("\x00")
        if text:
            return text[:500]
    return ""


def normalize_tag_text(value: Any) -> str:
    """Unicode-aware key for grouping tags; preserves the display spelling."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = text.replace("&", " and ")
    text = re.sub(r"[’‘´`]", "'", text)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _positive_number(value: str) -> Optional[int]:
    match = re.match(r"\s*(\d+)", str(value or ""))
    if not match:
        return None
    number = int(match.group(1))
    return number if number > 0 else None


def _year(value: str) -> Optional[str]:
    match = re.search(r"(?<!\d)(\d{4})(?!\d)", str(value or ""))
    if not match:
        return None
    year = int(match.group(1))
    return str(year) if 1000 <= year <= 2999 else None


def _parse_filename_metadata(filename: str) -> Tuple[str, str, Optional[int]]:
    """Extract a conservative 'Artist - Track' fallback from a filename.

    Supports common separators and an optional leading track number such as
    '02 Artist - Track.mp3'. Embedded audio tags always take precedence.
    """
    stem = str(filename or "").strip().replace("\\", "/").rsplit("/", 1)[-1]
    stem = re.sub(r"\.[^.]+$", "", stem).strip()
    if not stem:
        return "", "", None

    filename_track_number = None
    prefix = re.match(r"^\s*(?:\[(\d{1,3})\]|(\d{1,3}))[\s._-]+", stem)
    if prefix:
        number_text = prefix.group(1) or prefix.group(2)
        try:
            candidate_number = int(number_text)
            filename_track_number = candidate_number if candidate_number > 0 else None
        except (TypeError, ValueError, OverflowError):
            filename_track_number = None
        stem = stem[prefix.end():].strip()

    parts = re.split(r"\s+(?:-|–|—)\s+", stem, maxsplit=1)
    if len(parts) != 2:
        return "", stem[:300], filename_track_number

    artist = parts[0].strip(" \t-–—_")
    title = parts[1].strip(" \t-–—_")
    if not artist or not title:
        return "", stem[:300], filename_track_number
    return artist[:300], title[:300], filename_track_number


def extract_audio_metadata(audio_bytes: bytes, *, filename: str = "") -> Dict[str, Any]:
    """Read common ID3/Vorbis/MP4/FLAC tags without modifying the audio file."""
    if not isinstance(audio_bytes, (bytes, bytearray)) or not audio_bytes:
        raise ValueError("Пустой аудиофайл")
    if len(audio_bytes) > MAX_INDEX_AUDIO_BYTES:
        raise ValueError("Файл превышает лимит индексатора 20 МиБ")
    if MutagenFile is None:
        raise RuntimeError("Для чтения тегов установите Mutagen")

    audio = MutagenFile(BytesIO(bytes(audio_bytes)), easy=True)
    if audio is None:
        raise ValueError("Формат аудио не распознан")

    tags = getattr(audio, "tags", None)
    title_tag = _first(tags, "title", "TIT2", "\\xa9nam")
    artist_tag = _first(tags, "artist", "TPE1", "\\xa9ART")
    album_artist_tag = _first(tags, "albumartist", "album artist", "TPE2", "aART")
    filename_artist, filename_title, filename_track_number = _parse_filename_metadata(filename)
    fallback_title = re.sub(
        r"\.[^.]+$", "",
        str(filename or "").strip().replace("\\", "/").rsplit("/", 1)[-1]
    )
    title = title_tag or filename_title or fallback_title[:300]
    artist = artist_tag or filename_artist
    album_artist = album_artist_tag or artist
    album = _first(tags, "album", "TALB", "\\xa9alb")
    date = _first(tags, "date", "originaldate", "year", "TDRC", "TYER", "\\xa9day")
    genre = _first(tags, "genre", "TCON", "\\xa9gen")
    track_raw = _first(tags, "tracknumber", "track", "TRCK", "trkn")
    disc_raw = _first(tags, "discnumber", "disc", "TPOS", "disk")
    info = getattr(audio, "info", None)
    duration = getattr(info, "length", None)
    bitrate = getattr(info, "bitrate", None)
    sample_rate = getattr(info, "sample_rate", None)

    track_number = _positive_number(track_raw) or filename_track_number
    disc_number = _positive_number(disc_raw) or 1
    duration_ms = int(float(duration) * 1000) if duration and float(duration) > 0 else None

    artist_tag_present = normalize_tag_text(artist_tag) not in _UNKNOWN
    artist_known = normalize_tag_text(artist) not in _UNKNOWN
    album_artist_known = normalize_tag_text(album_artist) not in _UNKNOWN
    album_artist_tag_present = normalize_tag_text(album_artist_tag) not in _UNKNOWN
    album_known = bool(normalize_tag_text(album))
    completeness = sum((bool(title), artist_known, album_artist_tag_present, album_known))
    return {
        "title": title[:300],
        "artist": artist[:300] if artist_known else "",
        "album_artist": album_artist[:300] if album_artist_known else "",
        "album": album[:300] if album_known else "",
        "date": date[:40] or None,
        "year": _year(date),
        "genre": genre[:120] or None,
        "track_number": track_number,
        "disc_number": disc_number,
        "duration_ms": duration_ms,
        "bitrate_kbps": int(int(bitrate) / 1000) if bitrate else None,
        "sample_rate_hz": int(sample_rate) if sample_rate else None,
        "file_size_bytes": len(audio_bytes),
        "filename": str(filename or "")[:500],
        "has_artist_tag": artist_tag_present,
        "has_album_artist_tag": album_artist_tag_present,
        "has_album_tag": album_known,
        "artist_inferred_from_filename": bool(filename_artist and not artist_tag_present),
        "title_inferred_from_filename": bool(filename_title and not title_tag),
        "index_confidence": round(completeness / 4, 2),
    }


def group_release_candidates(
    records: Iterable[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Group tagged tracks into release candidates without guessing missing albums."""
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for record in records:
        album = str(record.get("album") or "").strip()
        album_artist = str(record.get("album_artist") or record.get("artist") or "").strip()
        album_key = normalize_tag_text(album)
        artist_key = normalize_tag_text(album_artist)
        if not album_key or not artist_key:
            continue
        groups[(artist_key, album_key)].append(dict(record))

    result: List[Dict[str, Any]] = []
    for (artist_key, album_key), tracks in groups.items():
        tracks.sort(key=lambda item: (
            int(item.get("disc_number") or 1),
            int(item.get("track_number") or 10**6),
            normalize_tag_text(item.get("title")),
        ))
        first = tracks[0]
        years = [str(item.get("year")) for item in tracks if item.get("year")]
        year = max(set(years), key=years.count) if years else None
        result.append({
            "artist_key": artist_key,
            "album_key": album_key,
            "artist": str(first.get("album_artist") or first.get("artist") or "").strip(),
            "title": str(first.get("album") or "").strip(),
            "year": year,
            "track_count": len(tracks),
            "tracks": tracks,
            "confidence": round(sum(float(item.get("index_confidence") or 0) for item in tracks) / len(tracks), 2),
        })
    result.sort(key=lambda item: (
        normalize_tag_text(item["artist"]),
        normalize_tag_text(item["title"]),
    ))
    return result
