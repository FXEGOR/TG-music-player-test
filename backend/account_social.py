# -*- coding: utf-8 -*-
"""Authenticated social/profile endpoints for FX Music Player.

Public identifiers are opaque FX IDs. Telegram numeric user IDs and private
media URLs are never included in public profile or playlist responses.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from typing import Any, Callable, Dict, Optional
from urllib.parse import urlparse

from flask import Blueprint, g, jsonify, request


FX_ID_RE = re.compile(r"^FX-[A-F0-9]{10}$")


def _safe_text(value: Any, limit: int, fallback: str = "") -> str:
    text = str(value or "").replace("\x00", "").strip()
    return text[:limit] if text else fallback


def _safe_avatar(value: Any) -> str:
    candidate = _safe_text(value, 1200)
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return ""
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1"} or host.endswith(".pythonanywhere.com"):
        return ""
    return candidate


def _get_or_create_profile(conn, internal_id: str, telegram_user: Dict[str, Any], now: str):
    row = conn.execute(
        "SELECT user_id, public_id, display_name, telegram_username, avatar_url FROM users WHERE user_id=?",
        (internal_id,),
    ).fetchone()
    if not row:
        raise RuntimeError("Authenticated user identity is missing")

    public_id = str(row["public_id"] or "").upper()
    if not FX_ID_RE.fullmatch(public_id):
        # The unique index is the final collision guard; UUID entropy makes a
        # collision practically impossible, while the loop handles it safely.
        public_id = ""
        for _ in range(5):
            candidate = "FX-" + uuid.uuid4().hex[:10].upper()
            exists = conn.execute(
                "SELECT 1 FROM users WHERE public_id=? LIMIT 1", (candidate,)
            ).fetchone()
            if not exists:
                public_id = candidate
                break
        if not public_id:
            raise RuntimeError("Could not allocate a public FX profile ID")

    full_name = " ".join(
        part for part in (
            _safe_text(telegram_user.get("first_name"), 100),
            _safe_text(telegram_user.get("last_name"), 100),
        ) if part
    ).strip()
    telegram_username = _safe_text(telegram_user.get("username"), 64).lstrip("@")
    display_name = full_name or telegram_username or "Пользователь FX"
    avatar_url = _safe_avatar(telegram_user.get("photo_url")) or _safe_avatar(row["avatar_url"])

    conn.execute(
        """UPDATE users
           SET public_id=?, display_name=?, telegram_username=?, avatar_url=?, updated_at=?
           WHERE user_id=?""",
        (public_id, display_name, telegram_username, avatar_url, now, internal_id),
    )
    return {
        "user_id": internal_id,
        "fx_id": public_id,
        "display_name": display_name,
        "telegram_username": telegram_username,
        "avatar_url": avatar_url,
    }


def _backup_for_user(conn, internal_id: str):
    identity = conn.execute(
        """SELECT provider_user_id FROM user_identities
           WHERE user_id=? AND provider='telegram' LIMIT 1""",
        (internal_id,),
    ).fetchone()
    if not identity:
        return None, None
    telegram_id = str(identity["provider_user_id"])
    keys = ("test_" + telegram_id, telegram_id)
    row = conn.execute(
        """SELECT user_id, data FROM backups WHERE user_id IN (?, ?)
           ORDER BY CASE user_id WHEN ? THEN 0 ELSE 1 END LIMIT 1""",
        (keys[0], keys[1], keys[0]),
    ).fetchone()
    if not row:
        return keys[0], {"tracks": [], "playlists": []}
    try:
        payload = json.loads(row["data"] or "{}")
    except (TypeError, ValueError):
        payload = {}
    if isinstance(payload, list):
        payload = {"tracks": payload, "playlists": []}
    if not isinstance(payload, dict):
        payload = {}
    return str(row["user_id"]), payload


def _playlist_summaries(payload: Dict[str, Any], *, public_only: bool):
    result = []
    playlists = payload.get("playlists")
    if not isinstance(playlists, list):
        return result
    for playlist in playlists[:300]:
        if not isinstance(playlist, dict):
            continue
        visibility = str(playlist.get("visibility") or "private").lower()
        if public_only and visibility != "public":
            continue
        playlist_id = _safe_text(playlist.get("id"), 100)
        if not playlist_id:
            continue
        tracks = playlist.get("tracks")
        result.append({
            "id": playlist_id,
            "name": _safe_text(playlist.get("name"), 160, "Без названия"),
            "description": _safe_text(playlist.get("description"), 500),
            "cover": (
                _safe_public_cover(playlist.get("cover"))
                if public_only else _safe_avatar(playlist.get("cover"))
            ),
            "visibility": "public" if visibility == "public" else "private",
            "track_count": len(tracks) if isinstance(tracks, list) else 0,
        })
    return result


def _safe_public_cover(value: Any) -> str:
    candidate = _safe_avatar(value)
    if not candidate:
        return ""
    host = (urlparse(candidate).hostname or "").lower()
    if host in {"api.telegram.org", "telegram.org"} or "telegram" in host:
        return ""
    return candidate


def _public_post_rows(conn, internal_id: str, limit: int = 100):
    rows = conn.execute(
        """SELECT public_id, body, created_at, updated_at
           FROM fx_user_posts WHERE user_id=?
           ORDER BY id DESC LIMIT ?""",
        (internal_id, max(1, min(int(limit), 100))),
    ).fetchall()
    return [{
        "id": str(row["public_id"]),
        "body": str(row["body"] or ""),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or ""),
    } for row in rows]


def create_account_social_blueprint(
    *,
    require_telegram_user: Callable,
    db_session: Callable,
    ensure_user_identity: Callable,
    utc_now: Callable,
    is_admin_provider: Optional[Callable[[str], bool]] = None,
) -> Blueprint:
    bp = Blueprint("fx_account_social", __name__)

    def _avatar_url(public_id: str, stored_url: Any) -> str:
        safe_url = _safe_avatar(stored_url)
        if safe_url:
            return safe_url
        safe_id = str(public_id or "").upper()
        if not FX_ID_RE.fullmatch(safe_id):
            return ""
        return request.url_root.rstrip("/") + "/api/profiles/" + safe_id + "/avatar"

    def _is_admin_for_internal_user(conn, internal_id: str) -> bool:
        if not is_admin_provider:
            return False
        identity = conn.execute(
            """SELECT provider_user_id FROM user_identities
               WHERE user_id=? AND provider='telegram' LIMIT 1""",
            (internal_id,),
        ).fetchone()
        if not identity:
            return False
        try:
            return bool(is_admin_provider(str(identity["provider_user_id"])))
        except Exception:
            return False

    def _is_current_admin() -> bool:
        if not is_admin_provider:
            return False
        try:
            return bool(is_admin_provider(str(g.telegram_user_id)))
        except Exception:
            return False

    def _current_profile(conn):
        internal_id = ensure_user_identity(conn, g.telegram_user_id)
        return _get_or_create_profile(conn, internal_id, g.telegram_user or {}, utc_now())

    def _profile_row(conn, fx_id: str):
        if not FX_ID_RE.fullmatch(str(fx_id or "").upper()):
            return None
        return conn.execute(
            """SELECT user_id, public_id, display_name, avatar_url
               FROM users WHERE public_id=? LIMIT 1""",
            (str(fx_id).upper(),),
        ).fetchone()

    @bp.get("/api/account/profile")
    @require_telegram_user
    def account_profile():
        try:
            with db_session() as conn:
                profile = _current_profile(conn)
                internal_id = profile["user_id"]
                friends = conn.execute(
                    """SELECT u.public_id, u.display_name, u.avatar_url
                       FROM fx_friendships f JOIN users u ON u.user_id=f.friend_user_id
                       WHERE f.user_id=? AND f.status='accepted'
                       ORDER BY lower(u.display_name) LIMIT 200""",
                    (internal_id,),
                ).fetchall()
                incoming = conn.execute(
                    """SELECT u.public_id, u.display_name, u.avatar_url
                       FROM fx_friendships f JOIN users u ON u.user_id=f.user_id
                       WHERE f.friend_user_id=? AND f.status='pending'
                         AND f.requested_by=f.user_id
                       ORDER BY f.created_at DESC LIMIT 100""",
                    (internal_id,),
                ).fetchall()
                post_count = conn.execute(
                    "SELECT COUNT(*) FROM fx_user_posts WHERE user_id=?",
                    (internal_id,),
                ).fetchone()[0]
                _, backup = _backup_for_user(conn, internal_id)
                return jsonify({
                    "status": "ok",
                    "fx_id": profile["fx_id"],
                    "display_name": profile["display_name"],
                    "telegram_username": profile["telegram_username"],
                    "avatar_url": _avatar_url(profile["fx_id"], profile["avatar_url"]),
                    "is_admin": _is_current_admin(),
                    "counts": {
                        "friends": len(friends),
                        "posts": int(post_count or 0),
                    },
                    "friends": [{
                        "fx_id": str(row["public_id"] or ""),
                        "name": str(row["display_name"] or "Пользователь FX"),
                        "avatar_url": _avatar_url(row["public_id"], row["avatar_url"]),
                    } for row in friends],
                    "incoming_requests": [{
                        "fx_id": str(row["public_id"] or ""),
                        "name": str(row["display_name"] or "Пользователь FX"),
                        "avatar_url": _avatar_url(row["public_id"], row["avatar_url"]),
                    } for row in incoming],
                    "playlists": _playlist_summaries(backup, public_only=False),
                    "posts": _public_post_rows(conn, internal_id, 100),
                })
        except (sqlite3.Error, RuntimeError):
            return jsonify({"status": "error", "message": "Не удалось загрузить профиль FX"}), 500

    @bp.post("/api/account/friends")
    @require_telegram_user
    def request_friend():
        data = request.get_json(silent=True) or {}
        target_fx_id = _safe_text(data.get("fx_id"), 24).upper()
        if not FX_ID_RE.fullmatch(target_fx_id):
            return jsonify({"status": "error", "message": "Укажи корректный FX ID вида FX-XXXXXXXXXX"}), 400
        try:
            with db_session() as conn:
                current = _current_profile(conn)
                target = _profile_row(conn, target_fx_id)
                if not target:
                    return jsonify({"status": "error", "message": "Профиль FX не найден. Пользователь должен хотя бы один раз открыть раздел «Аккаунт»."}), 404
                if target["user_id"] == current["user_id"]:
                    return jsonify({"status": "error", "message": "Нельзя добавить самого себя"}), 400

                reverse = conn.execute(
                    """SELECT status FROM fx_friendships
                       WHERE user_id=? AND friend_user_id=?""",
                    (target["user_id"], current["user_id"]),
                ).fetchone()
                if reverse and reverse["status"] == "accepted":
                    return jsonify({"status": "ok", "already_friends": True})
                if reverse and reverse["status"] == "pending":
                    conn.execute(
                        """UPDATE fx_friendships SET status='accepted', updated_at=?
                           WHERE user_id=? AND friend_user_id=?""",
                        (utc_now(), target["user_id"], current["user_id"]),
                    )
                    conn.execute(
                        """INSERT INTO fx_friendships
                           (user_id, friend_user_id, status, requested_by, created_at, updated_at)
                           VALUES (?, ?, 'accepted', ?, ?, ?)
                           ON CONFLICT(user_id, friend_user_id) DO UPDATE SET
                             status='accepted', updated_at=excluded.updated_at""",
                        (current["user_id"], target["user_id"], target["user_id"], utc_now(), utc_now()),
                    )
                    return jsonify({"status": "ok", "accepted_mutual_request": True})

                existing = conn.execute(
                    """SELECT status FROM fx_friendships
                       WHERE user_id=? AND friend_user_id=?""",
                    (current["user_id"], target["user_id"]),
                ).fetchone()
                if existing:
                    return jsonify({"status": "ok", "already_pending": existing["status"] == "pending",
                                    "already_friends": existing["status"] == "accepted"})
                now = utc_now()
                conn.execute(
                    """INSERT INTO fx_friendships
                       (user_id, friend_user_id, status, requested_by, created_at, updated_at)
                       VALUES (?, ?, 'pending', ?, ?, ?)""",
                    (current["user_id"], target["user_id"], current["user_id"], now, now),
                )
                return jsonify({"status": "ok", "request_sent": True})
        except sqlite3.Error:
            return jsonify({"status": "error", "message": "Не удалось отправить заявку в друзья"}), 500

    @bp.post("/api/account/friends/<fx_id>/accept")
    @require_telegram_user
    def accept_friend(fx_id: str):
        target_fx_id = _safe_text(fx_id, 24).upper()
        try:
            with db_session() as conn:
                current = _current_profile(conn)
                target = _profile_row(conn, target_fx_id)
                if not target:
                    return jsonify({"status": "error", "message": "Профиль FX не найден"}), 404
                now = utc_now()
                cursor = conn.execute(
                    """UPDATE fx_friendships SET status='accepted', updated_at=?
                       WHERE user_id=? AND friend_user_id=? AND status='pending'
                         AND requested_by=user_id""",
                    (now, target["user_id"], current["user_id"]),
                )
                if cursor.rowcount != 1:
                    return jsonify({"status": "error", "message": "Заявка не найдена или уже обработана"}), 404
                conn.execute(
                    """INSERT INTO fx_friendships
                       (user_id, friend_user_id, status, requested_by, created_at, updated_at)
                       VALUES (?, ?, 'accepted', ?, ?, ?)
                       ON CONFLICT(user_id, friend_user_id) DO UPDATE SET
                         status='accepted', updated_at=excluded.updated_at""",
                    (current["user_id"], target["user_id"], target["user_id"], now, now),
                )
                return jsonify({"status": "ok"})
        except sqlite3.Error:
            return jsonify({"status": "error", "message": "Не удалось принять заявку"}), 500

    @bp.delete("/api/account/friends/<fx_id>")
    @require_telegram_user
    def remove_friend(fx_id: str):
        target_fx_id = _safe_text(fx_id, 24).upper()
        try:
            with db_session() as conn:
                current = _current_profile(conn)
                target = _profile_row(conn, target_fx_id)
                if not target:
                    return jsonify({"status": "error", "message": "Профиль FX не найден"}), 404
                conn.execute(
                    "DELETE FROM fx_friendships WHERE user_id=? AND friend_user_id=?",
                    (current["user_id"], target["user_id"]),
                )
                conn.execute(
                    "DELETE FROM fx_friendships WHERE user_id=? AND friend_user_id=?",
                    (target["user_id"], current["user_id"]),
                )
            return jsonify({"status": "ok"})
        except sqlite3.Error:
            return jsonify({"status": "error", "message": "Не удалось удалить друга"}), 500

    @bp.post("/api/account/posts")
    @require_telegram_user
    def create_post():
        data = request.get_json(silent=True) or {}
        body = str(data.get("body") or "").replace("\x00", "").strip()
        if not body:
            return jsonify({"status": "error", "message": "Напиши текст записи"}), 400
        if len(body) > 2000:
            return jsonify({"status": "error", "message": "Запись не должна превышать 2000 символов"}), 400
        try:
            with db_session() as conn:
                profile = _current_profile(conn)
                count = conn.execute(
                    "SELECT COUNT(*) FROM fx_user_posts WHERE user_id=?",
                    (profile["user_id"],),
                ).fetchone()[0]
                if int(count or 0) >= 500:
                    return jsonify({"status": "error", "message": "Достигнут лимит в 500 записей профиля"}), 429
                now = utc_now()
                public_post_id = uuid.uuid4().hex[:16]
                conn.execute(
                    """INSERT INTO fx_user_posts
                       (public_id, user_id, body, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (public_post_id, profile["user_id"], body, now, now),
                )
                return jsonify({
                    "status": "ok",
                    "post": {
                        "id": public_post_id,
                        "body": body,
                        "created_at": now,
                        "updated_at": now,
                    },
                }), 201
        except sqlite3.Error:
            return jsonify({"status": "error", "message": "Не удалось опубликовать запись"}), 500

    @bp.delete("/api/account/posts/<post_id>")
    @require_telegram_user
    def delete_post(post_id: str):
        try:
            with db_session() as conn:
                internal_id = ensure_user_identity(conn, g.telegram_user_id)
                cursor = conn.execute(
                    "DELETE FROM fx_user_posts WHERE public_id=? AND user_id=?",
                    (_safe_text(post_id, 32), internal_id),
                )
                if cursor.rowcount != 1:
                    return jsonify({"status": "error", "message": "Запись не найдена"}), 404
            return jsonify({"status": "ok"})
        except sqlite3.Error:
            return jsonify({"status": "error", "message": "Не удалось удалить запись"}), 500

    @bp.get("/api/profiles/<fx_id>")
    def public_profile(fx_id: str):
        try:
            with db_session() as conn:
                profile = _profile_row(conn, _safe_text(fx_id, 24).upper())
                if not profile:
                    return jsonify({"status": "error", "message": "Публичный профиль FX не найден"}), 404
                internal_id = str(profile["user_id"])
                friends_count = conn.execute(
                    """SELECT COUNT(*) FROM fx_friendships
                       WHERE user_id=? AND status='accepted'""",
                    (internal_id,),
                ).fetchone()[0]
                posts_count = conn.execute(
                    "SELECT COUNT(*) FROM fx_user_posts WHERE user_id=?",
                    (internal_id,),
                ).fetchone()[0]
                _, backup = _backup_for_user(conn, internal_id)
                public_playlists = _playlist_summaries(backup, public_only=True)
                public_id = str(profile["public_id"] or "")
                return jsonify({
                    "status": "ok",
                    "fx_id": public_id,
                    "display_name": str(profile["display_name"] or "Пользователь FX"),
                    "avatar_url": _avatar_url(public_id, profile["avatar_url"]),
                    "is_admin": _is_admin_for_internal_user(conn, internal_id),
                    "counts": {
                        "friends": int(friends_count or 0),
                        "posts": int(posts_count or 0),
                        "public_playlists": len(public_playlists),
                    },
                    "posts": _public_post_rows(conn, internal_id, 100),
                    "playlists": public_playlists,
                })
        except sqlite3.Error:
            return jsonify({"status": "error", "message": "Не удалось открыть публичный профиль FX"}), 500

    @bp.get("/api/playlists/<fx_id>/<path:playlist_id>")
    def public_playlist(fx_id: str, playlist_id: str):
        try:
            with db_session() as conn:
                profile = _profile_row(conn, _safe_text(fx_id, 24).upper())
                if not profile:
                    return jsonify({"status": "error", "message": "Профиль FX не найден"}), 404
                _, backup = _backup_for_user(conn, str(profile["user_id"]))
                playlists = backup.get("playlists")
                if not isinstance(playlists, list):
                    playlists = []
                playlist = next((
                    item for item in playlists
                    if isinstance(item, dict)
                    and str(item.get("id") or "") == str(playlist_id)
                    and str(item.get("visibility") or "private").lower() == "public"
                ), None)
                if not playlist:
                    return jsonify({"status": "error", "message": "Плейлист не найден или закрыт настройками приватности"}), 404

                safe_tracks = []
                raw_tracks = playlist.get("tracks")
                if isinstance(raw_tracks, list):
                    for track in raw_tracks[:500]:
                        if not isinstance(track, dict):
                            continue
                        safe_tracks.append({
                            "title": _safe_text(track.get("title"), 300, "Без названия"),
                            "artist": _safe_text(track.get("artist"), 200),
                            "cover": _safe_public_cover(track.get("cover") or track.get("cover_large")),
                            "duration": max(0, min(int(float(track.get("duration") or 0)), 86400))
                                if str(track.get("duration") or "").replace(".", "", 1).isdigit() else 0,
                            "catalog_track_id": _safe_text(
                                track.get("catalogTrackId") or track.get("catalog_track_id"), 128
                            ),
                            "catalog_artist_public_id": _safe_text(
                                track.get("catalogArtistPublicId") or track.get("catalog_artist_public_id"), 128
                            ),
                        })
                return jsonify({
                    "status": "ok",
                    "owner": {
                        "fx_id": str(profile["public_id"]),
                        "display_name": str(profile["display_name"] or "Пользователь FX"),
                    },
                    "playlist": {
                        "id": str(playlist.get("id") or ""),
                        "name": _safe_text(playlist.get("name"), 160, "Без названия"),
                        "description": _safe_text(playlist.get("description"), 1000),
                        "cover": _safe_public_cover(playlist.get("cover")),
                        "track_count": len(safe_tracks),
                        "tracks": safe_tracks,
                    },
                })
        except (sqlite3.Error, TypeError, ValueError):
            return jsonify({"status": "error", "message": "Не удалось загрузить публичный плейлист"}), 500

    return bp
