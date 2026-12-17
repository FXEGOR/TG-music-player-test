"""Safe parsing helpers for personal YouTube channel collection cards."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse


_CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_HANDLE_RE = re.compile(r"^@[A-Za-z0-9._-]{3,30}$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
_ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}


def parse_youtube_channel_reference(value: Any) -> Optional[Dict[str, str]]:
    """Parse only supported public YouTube channel references.

    Accepted references are channel URLs (/channel/UC...), handle URLs
    (/@handle), legacy username URLs (/user/name), raw @handles and raw
    channel IDs. Video links and arbitrary hosts are deliberately rejected.
    """
    raw = str(value or "").strip()
    if not raw:
        return None

    if _CHANNEL_ID_RE.fullmatch(raw):
        return {"filter": "id", "value": raw, "channel_url": f"https://www.youtube.com/channel/{raw}"}
    if _HANDLE_RE.fullmatch(raw):
        return {"filter": "forHandle", "value": raw[1:], "channel_url": f"https://www.youtube.com/{raw}"}

    candidate = raw if "://" in raw else "https://" + raw
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return None
    host = (parsed.hostname or "").casefold()
    if parsed.scheme != "https" or host not in _ALLOWED_HOSTS:
        return None

    parts = [part for part in parsed.path.split("/") if part]
    if not parts:
        return None

    first = parts[0]
    if first.startswith("@") and _HANDLE_RE.fullmatch(first):
        return {
            "filter": "forHandle",
            "value": first[1:],
            "channel_url": f"https://www.youtube.com/{first}",
        }
    if first == "channel" and len(parts) >= 2 and _CHANNEL_ID_RE.fullmatch(parts[1]):
        channel_id = parts[1]
        return {
            "filter": "id",
            "value": channel_id,
            "channel_url": f"https://www.youtube.com/channel/{channel_id}",
        }
    if first == "user" and len(parts) >= 2 and _USERNAME_RE.fullmatch(parts[1]):
        username = parts[1]
        return {
            "filter": "forUsername",
            "value": username,
            "channel_url": f"https://www.youtube.com/user/{username}",
        }
    return None


def channel_resource_to_collection_item(resource: Any) -> Optional[Dict[str, Any]]:
    """Convert a YouTube channels.list resource to a safe personal card payload."""
    if not isinstance(resource, dict):
        return None
    channel_id = str(resource.get("id") or "").strip()
    if not _CHANNEL_ID_RE.fullmatch(channel_id):
        return None
    snippet = resource.get("snippet") or {}
    details = resource.get("contentDetails") or {}
    related = details.get("relatedPlaylists") or {}
    title = str(snippet.get("title") or "").strip()[:200]
    if not title:
        return None

    thumbnails = snippet.get("thumbnails") or {}
    image_url = ""
    for key in ("high", "medium", "default"):
        thumb = thumbnails.get(key) or {}
        candidate = str(thumb.get("url") or "").strip()
        if candidate.startswith("https://"):
            image_url = candidate[:2000]
            break

    handle = str(snippet.get("customUrl") or "").strip()
    description = str(snippet.get("description") or "").strip()[:1000]
    return {
        "channel_id": channel_id,
        "title": title,
        "description": description,
        "handle": handle,
        "image_url": image_url,
        "channel_url": f"https://www.youtube.com/channel/{channel_id}",
        "uploads_playlist_id": str(related.get("uploads") or "")[:128],
    }


def playlist_items_to_videos(payload: Any, *, fallback_channel: Optional[Dict[str, Any]] = None) -> list:
    """Convert a YouTube playlistItems.list response to public video cards."""
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        return []
    channel = fallback_channel or {}
    videos = []
    for raw in payload["items"]:
        if not isinstance(raw, dict):
            continue
        snippet = raw.get("snippet") or {}
        details = raw.get("contentDetails") or {}
        resource = snippet.get("resourceId") or {}
        video_id = str(details.get("videoId") or resource.get("videoId") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            continue

        thumbnails = snippet.get("thumbnails") or {}
        thumbnail = ""
        for key in ("high", "medium", "standard", "default"):
            item = thumbnails.get(key) or {}
            candidate = str(item.get("url") or "").strip()
            if candidate.startswith("https://"):
                thumbnail = candidate[:2000]
                break

        videos.append({
            "video_id": video_id,
            "title": str(snippet.get("title") or "YouTube video")[:300],
            "description": str(snippet.get("description") or "")[:500],
            "thumbnail_url": thumbnail,
            "published_at": str(
                snippet.get("publishedAt") or details.get("videoPublishedAt") or ""
            )[:40],
            "channel_id": str(snippet.get("channelId") or channel.get("channel_id") or ""),
            "channel_title": str(
                snippet.get("channelTitle") or channel.get("title") or ""
            )[:200],
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
        })
    return videos



def youtube_video_resource_to_item(resource: Any) -> Optional[Dict[str, Any]]:
    """Convert a YouTube videos.list resource to a safe public video card."""
    if not isinstance(resource, dict):
        return None
    video_id = str(resource.get("id") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return None
    snippet = resource.get("snippet") or {}
    thumbnails = snippet.get("thumbnails") or {}
    thumbnail = ""
    for key in ("maxres", "high", "standard", "medium", "default"):
        item = thumbnails.get(key) or {}
        candidate = str(item.get("url") or "").strip()
        if candidate.startswith("https://"):
            thumbnail = candidate[:2000]
            break
    return {
        "video_id": video_id,
        "title": str(snippet.get("title") or "YouTube video")[:300],
        "description": str(snippet.get("description") or "")[:500],
        "thumbnail_url": thumbnail,
        "published_at": str(snippet.get("publishedAt") or "")[:40],
        "channel_id": str(snippet.get("channelId") or ""),
        "channel_title": str(snippet.get("channelTitle") or "")[:200],
        "video_url": "https://www.youtube.com/watch?v=" + video_id,
    }
