"""Conservative duplicate suggestions for personal Telegram media intake."""
from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Iterable, List, Mapping

UNKNOWN_ARTIST_VALUES = {
    "", "telegram", "<unknown>", "unknown", "unknown artist",
    "неизвестен", "неизвестно", "без исполнителя", "n/a", "n.a.",
    "none", "null", "-",
}


def normalize_catalog_match_text(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold().strip()
    text = re.sub(r"\.(mp3|m4a|ogg|oga|wav|flac|aac|mp4|webm|mov|m4v)$", "", text)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _similarity(left: object, right: object) -> float:
    a = normalize_catalog_match_text(left)
    b = normalize_catalog_match_text(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if len(a) >= 4 and (a in b or b in a):
        return 0.88
    return difflib.SequenceMatcher(None, a, b).ratio()


def is_known_artist(value: object) -> bool:
    return normalize_catalog_match_text(value) not in UNKNOWN_ARTIST_VALUES


def find_catalog_matches(
    title: str,
    artist: str,
    catalog_rows: Iterable[Mapping[str, object]],
    limit: int = 5,
) -> List[dict]:
    """Return exact or probable title+primary-artist matches for human review."""
    expected_artist = str(artist or "").strip() if is_known_artist(artist) else ""
    normalized_title = normalize_catalog_match_text(title)
    normalized_artist = normalize_catalog_match_text(expected_artist)
    matches = []

    for row in catalog_rows:
        candidate_title = str(row.get("title") or "")
        title_score = _similarity(title, candidate_title)
        if title_score < 0.84:
            continue

        candidate_artist = str(row.get("primary_artist") or "")
        if expected_artist:
            artist_score = _similarity(expected_artist, candidate_artist)
            if artist_score < 0.78:
                continue
            exact = (
                normalized_title == normalize_catalog_match_text(candidate_title)
                and normalized_artist == normalize_catalog_match_text(candidate_artist)
            )
        else:
            # Unknown source credits cannot prove that same-title recordings match.
            if title_score < 0.98:
                continue
            exact = False

        matches.append({
            "public_id": row.get("public_id"),
            "title": candidate_title,
            "artist_names": str(row.get("artist_names") or ""),
            "match_type": "exact" if exact else "possible",
            "title_score": round(title_score, 3),
        })

    matches.sort(key=lambda item: (
        0 if item["match_type"] == "exact" else 1,
        -item["title_score"],
        str(item["title"]).casefold(),
    ))
    return matches[:max(1, int(limit))]
