"""Admin-only API for the FX music catalogue.

The host application must register this blueprint with its existing
Telegram WebApp authentication decorator and an allow-list provider.
"""
from __future__ import annotations

import re
import uuid
from contextlib import contextmanager
from functools import wraps
from typing import Callable, Iterable, Optional
from urllib.parse import urlparse

from flask import Blueprint, current_app, g, jsonify, request

from .catalog_db import connect_catalog_db, initialize_catalog_db


TRACK_VERSION_TYPES = {
    "original", "remix", "live", "acoustic", "remaster", "edit",
    "instrumental", "demo", "cover", "mashup", "extended",
    "radio_edit", "other",
}
TRACK_STATUSES = {"draft", "needs_review", "verified", "rejected"}
ARTWORK_RIGHTS_STATUSES = {"unknown", "personal", "licensed", "public_domain", "user_supplied", "not_cleared"}
ARTIST_TYPES = {"person", "group", "project", "orchestra", "other", "unknown"}


def parse_admin_ids(raw: object) -> set[str]:
    """Normalize FX_CATALOG_ADMIN_IDS from env/private config."""
    if raw is None:
        return set()
    if isinstance(raw, (list, tuple, set)):
        parts = raw
    else:
        parts = re.split(r"[,;\s]+", str(raw))
    return {str(item).strip() for item in parts if str(item).strip().isdigit()}


def _json_error(message: str, status: int = 400):
    return jsonify({"status": "error", "message": message}), status


def _text(value, *, required=False, max_length=500) -> Optional[str]:
    if value is None:
        return None
    result = str(value).strip()
    if required and not result:
        raise ValueError("Поле обязательно")
    if len(result) > max_length:
        raise ValueError(f"Слишком длинное значение (максимум {max_length})")
    return result or None


def _duration_ms(value):
    if value in (None, ""):
        return None
    number = int(value)
    if number < 0 or number > 24 * 60 * 60 * 1000:
        raise ValueError("Некорректная длительность")
    return number


def _https_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Для обложки нужна полная HTTPS-ссылка")
    return value


def _record_edit(conn, entity_type: str, entity_id: int, field: str,
                 old_value, new_value, actor_id: str) -> None:
    if old_value == new_value:
        return
    conn.execute(
        """INSERT INTO metadata_edits
           (entity_type, entity_id, field_name, old_value, new_value,
            actor_type, actor_id, reason)
           VALUES (?, ?, ?, ?, ?, 'catalog_admin', ?, 'Ручная правка в FX Catalog')""",
        (entity_type, entity_id, field, None if old_value is None else str(old_value),
         None if new_value is None else str(new_value), actor_id),
    )
    if entity_type in {"artist", "release", "track", "genre"}:
        conn.execute(
            """INSERT INTO metadata_provenance
               (entity_type, entity_id, field_name, source_type, source_name,
                confidence, verification_status, is_manual_override)
               VALUES (?, ?, ?, 'manual', 'FX Catalog Admin', 1.0, 'confirmed', 1)""",
            (entity_type, entity_id, field),
        )


ARTIST_ROLES = {"primary", "featured", "remixer", "producer", "composer", "lyricist", "vocalist", "performer", "other"}
PLACEHOLDER_ARTIST_NAMES = {
    "telegram", "<unknown>", "unknown", "unknown artist", "неизвестен",
    "неизвестно", "без исполнителя", "n/a", "n.a.", "none", "null", "-",
}


def _resolve_track_artists(conn, raw_artists, actor_id: str):
    """Resolve existing artists or create new ones while saving a track."""
    if not isinstance(raw_artists, list):
        raise ValueError("artists должен быть списком")
    if len(raw_artists) > 20:
        raise ValueError("У одного трека может быть не более 20 исполнителей")

    resolved = []
    seen = set()
    primary_assigned = False
    for position, item in enumerate(raw_artists):
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict):
            raise ValueError("Некорректная запись исполнителя")

        raw_id = item.get("id", item.get("artist_id"))
        artist_id = int(raw_id) if raw_id not in (None, "") else None
        name = _text(item.get("name"), required=artist_id is None, max_length=200)
        role = _text(item.get("role") or ("primary" if position == 0 else "featured"))
        if role not in ARTIST_ROLES:
            raise ValueError("Неизвестная роль исполнителя")
        if artist_id is None and (not name or name.casefold() in PLACEHOLDER_ARTIST_NAMES):
            raise ValueError("Укажите настоящее имя исполнителя, а не служебное значение")

        if artist_id is not None:
            artist = conn.execute("SELECT id, name FROM artists WHERE id=?", (artist_id,)).fetchone()
            if not artist:
                raise ValueError("Исполнитель не найден")
            artist_id = int(artist["id"])
            name = artist["name"]
        else:
            artist = conn.execute(
                "SELECT id, name FROM artists WHERE name=? COLLATE NOCASE ORDER BY id LIMIT 1",
                (name,),
            ).fetchone()
            if artist:
                artist_id = int(artist["id"])
                name = artist["name"]
            else:
                public_id = str(uuid.uuid4())
                cursor = conn.execute(
                    """INSERT INTO artists (public_id, name, artist_type, verification_status)
                       VALUES (?, ?, 'unknown', 'needs_review')""",
                    (public_id, name),
                )
                artist_id = int(cursor.lastrowid)
                _record_edit(conn, "artist", artist_id, "name", None, name, actor_id)

        if role == "primary":
            if primary_assigned:
                role = "featured"
            else:
                primary_assigned = True
        key = (artist_id, role)
        if key in seen:
            continue
        seen.add(key)
        resolved.append({"id": artist_id, "name": name, "role": role, "position": position})

    if resolved and not primary_assigned:
        resolved[0]["role"] = "primary"
    return resolved


def create_catalog_admin_blueprint(
    *,
    require_telegram_user: Callable,
    admin_ids_provider: Callable[[], Iterable[str]],
    database_path=None,
    initialize: bool = True,
) -> Blueprint:
    """Create the catalogue API, reusing the host app's verified Telegram auth."""
    if initialize:
        initialize_catalog_db(database_path)

    bp = Blueprint("fx_catalog_admin", __name__)

    @contextmanager
    def connect():
        connection = connect_catalog_db(database_path)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def is_admin() -> bool:
        try:
            allowed = {str(item).strip() for item in admin_ids_provider() if str(item).strip()}
        except Exception:
            current_app.logger.exception("Could not read FX catalog admin allow-list")
            allowed = set()
        return str(getattr(g, "telegram_user_id", "")) in allowed

    def admin_required(view):
        @wraps(view)
        @require_telegram_user
        def wrapped(*args, **kwargs):
            if not is_admin():
                return jsonify({"status": "error", "code": "CATALOG_ADMIN_REQUIRED",
                                "message": "Нет доступа к управлению каталогом"}), 403
            return view(*args, **kwargs)
        return wrapped

    @bp.get("/api/catalog/admin/status")
    @require_telegram_user
    def admin_status():
        return jsonify({"status": "ok", "is_admin": is_admin()})

    @bp.get("/api/catalog/admin/stats")
    @admin_required
    def stats():
        try:
            with connect() as conn:
                result = {}
                for key, table in (("tracks", "tracks"), ("artists", "artists"),
                                   ("releases", "releases"), ("genres", "genres")):
                    result[key] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            return jsonify({"status": "ok", "counts": result})
        except Exception:
            current_app.logger.exception("Catalog stats request failed")
            return _json_error("Не удалось прочитать каталог", 500)

    @bp.get("/api/catalog/admin/tracks")
    @admin_required
    def list_tracks():
        query = (request.args.get("q") or "").strip()[:120]
        try:
            limit = max(1, min(int(request.args.get("limit", 50)), 100))
            offset = max(0, min(int(request.args.get("offset", 0)), 1_000_000))
        except ValueError:
            return _json_error("Некорректная пагинация")
        like = f"%{query}%"
        where = """
            WHERE (? = '' OR t.title LIKE ? COLLATE NOCASE
              OR EXISTS (SELECT 1 FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                         WHERE ta.track_id=t.id AND a.name LIKE ? COLLATE NOCASE)
              OR EXISTS (SELECT 1 FROM track_genres tg JOIN genres ge ON ge.id=tg.genre_id
                         WHERE tg.track_id=t.id AND ge.name LIKE ? COLLATE NOCASE))
        """
        try:
            with connect() as conn:
                total = conn.execute(
                    "SELECT COUNT(*) FROM tracks t " + where,
                    (query, like, like, like),
                ).fetchone()[0]
                rows = conn.execute(
                    """SELECT t.public_id, t.title, t.version_label, t.version_type,
                              t.duration_ms, t.verification_status, t.updated_at,
                              (SELECT group_concat(a.name, ', ')
                                 FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                                WHERE ta.track_id=t.id) AS artist_names,
                              (SELECT group_concat(ge.name, ', ')
                                 FROM track_genres tg JOIN genres ge ON ge.id=tg.genre_id
                                WHERE tg.track_id=t.id) AS genre_names
                       FROM tracks t """ + where +
                    " ORDER BY t.updated_at DESC, t.id DESC LIMIT ? OFFSET ?",
                    (query, like, like, like, limit, offset),
                ).fetchall()
            return jsonify({"status": "ok", "total": int(total), "limit": limit,
                            "offset": offset, "items": [dict(row) for row in rows]})
        except Exception:
            current_app.logger.exception("Catalog track search failed")
            return _json_error("Не удалось выполнить поиск треков", 500)

    @bp.get("/api/catalog/admin/tracks/<public_id>")
    @admin_required
    def get_track(public_id: str):
        try:
            with connect() as conn:
                row = conn.execute("SELECT * FROM tracks WHERE public_id=?", (public_id,)).fetchone()
                if not row:
                    return _json_error("Трек не найден", 404)
                track = dict(row)
                track["artists"] = [dict(x) for x in conn.execute(
                    """SELECT a.id, a.public_id, a.name, ta.role, ta.position
                       FROM track_artists ta JOIN artists a ON a.id=ta.artist_id
                       WHERE ta.track_id=? ORDER BY ta.position, ta.role, a.name""", (row["id"],)
                ).fetchall()]
                track["genres"] = [dict(x) for x in conn.execute(
                    """SELECT ge.id, ge.name, ge.parent_id, tg.is_primary
                       FROM track_genres tg JOIN genres ge ON ge.id=tg.genre_id
                       WHERE tg.track_id=? ORDER BY tg.is_primary DESC, ge.name""", (row["id"],)
                ).fetchall()]
                art = conn.execute(
                    """SELECT aa.source_url, aa.rights_status FROM track_artworks ta
                       JOIN artwork_assets aa ON aa.id=ta.artwork_id
                       WHERE ta.track_id=? AND ta.is_primary=1 LIMIT 1""", (row["id"],)
                ).fetchone()
                track["artwork_url"] = art["source_url"] if art else ""
                track["artwork_rights_status"] = art["rights_status"] if art else "unknown"
                track["releases"] = [dict(x) for x in conn.execute(
                    """SELECT r.public_id, r.title, rt.disc_number, rt.track_number
                       FROM release_tracks rt JOIN releases r ON r.id=rt.release_id
                       WHERE rt.track_id=? ORDER BY r.title""", (row["id"],)
                ).fetchall()]
                track["audio_sources"] = [dict(x) for x in conn.execute(
                    """SELECT id, source_type, provider, mime_type, duration_ms,
                              availability_status, rights_status
                       FROM audio_sources
                       WHERE track_id=?
                       ORDER BY CASE availability_status
                                  WHEN 'available' THEN 0 WHEN 'unknown' THEN 1 ELSE 2 END,
                                id""",
                    (row["id"],)
                ).fetchall()]
                # Prefer the track's canonical duration, but fall back to the
                # duration measured from its linked audio source when metadata
                # has not yet been copied onto the track record.
                if track.get("duration_ms") is None:
                    track["duration_ms"] = next(
                        (int(source["duration_ms"]) for source in track["audio_sources"]
                         if source.get("duration_ms") is not None),
                        None,
                    )
            return jsonify({"status": "ok", "item": track})
        except Exception:
            current_app.logger.exception("Catalog track detail failed")
            return _json_error("Не удалось прочитать трек", 500)

    @bp.get("/api/catalog/admin/artists")
    @admin_required
    def list_artists():
        query = (request.args.get("q") or "").strip()[:120]
        like = f"%{query}%"
        try:
            with connect() as conn:
                rows = conn.execute(
                    """SELECT id, public_id, name, artist_type, verification_status
                       FROM artists WHERE (?='' OR name LIKE ? COLLATE NOCASE
                         OR sort_name LIKE ? COLLATE NOCASE)
                       ORDER BY name COLLATE NOCASE LIMIT 100""",
                    (query, like, like),
                ).fetchall()
            return jsonify({"status": "ok", "items": [dict(row) for row in rows]})
        except Exception:
            current_app.logger.exception("Catalog artist search failed")
            return _json_error("Не удалось прочитать исполнителей", 500)

    @bp.post("/api/catalog/admin/artists")
    @admin_required
    def create_artist():
        data = request.get_json(silent=True) or {}
        try:
            name = _text(data.get("name"), required=True, max_length=200)
            artist_type = _text(data.get("artist_type") or "unknown")
            if artist_type not in ARTIST_TYPES:
                return _json_error("Неизвестный тип исполнителя")
            description = _text(data.get("description"), max_length=5000)
            public_id = str(uuid.uuid4())
            with connect() as conn:
                cursor = conn.execute(
                    """INSERT INTO artists (public_id, name, artist_type, description, verification_status)
                       VALUES (?, ?, ?, ?, 'needs_review')""",
                    (public_id, name, artist_type, description),
                )
                artist_id = int(cursor.lastrowid)
                _record_edit(conn, "artist", artist_id, "name", None, name, str(g.telegram_user_id))
                if description:
                    _record_edit(conn, "artist", artist_id, "description", None, description, str(g.telegram_user_id))
            return jsonify({"status": "ok", "id": artist_id, "public_id": public_id}), 201
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog artist creation failed")
            return _json_error("Не удалось создать исполнителя", 500)

    @bp.get("/api/catalog/admin/genres")
    @admin_required
    def list_genres():
        try:
            with connect() as conn:
                rows = conn.execute(
                    """SELECT ge.id, ge.name, ge.slug, ge.parent_id, parent.name AS parent_name
                       FROM genres ge LEFT JOIN genres parent ON parent.id=ge.parent_id
                       ORDER BY COALESCE(parent.name, ge.name) COLLATE NOCASE, ge.name COLLATE NOCASE"""
                ).fetchall()
            return jsonify({"status": "ok", "items": [dict(row) for row in rows]})
        except Exception:
            current_app.logger.exception("Catalog genre list failed")
            return _json_error("Не удалось прочитать жанры", 500)

    @bp.post("/api/catalog/admin/genres")
    @admin_required
    def create_genre():
        data = request.get_json(silent=True) or {}
        try:
            name = _text(data.get("name"), required=True, max_length=100)
            supplied_slug = _text(data.get("slug"), max_length=120)
            slug = supplied_slug or (re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
                                     or "genre-" + uuid.uuid4().hex[:10])
            parent_id = data.get("parent_id")
            parent_id = int(parent_id) if parent_id not in (None, "") else None
            with connect() as conn:
                if parent_id is not None and not conn.execute("SELECT 1 FROM genres WHERE id=?", (parent_id,)).fetchone():
                    return _json_error("Родительский жанр не найден")
                cursor = conn.execute(
                    "INSERT INTO genres (name, slug, parent_id) VALUES (?, ?, ?)",
                    (name, slug, parent_id),
                )
                genre_id = int(cursor.lastrowid)
            return jsonify({"status": "ok", "id": genre_id}), 201
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                return _json_error("Такой slug уже существует", 409)
            current_app.logger.exception("Catalog genre creation failed")
            return _json_error("Не удалось создать жанр", 500)

    @bp.post("/api/catalog/admin/tracks")
    @admin_required
    def create_track():
        data = request.get_json(silent=True) or {}
        try:
            title = _text(data.get("title"), required=True, max_length=300)
            version_type = _text(data.get("version_type") or "original")
            if version_type not in TRACK_VERSION_TYPES:
                return _json_error("Неизвестный тип версии трека")
            version_label = _text(data.get("version_label"), max_length=200)
            notes = _text(data.get("notes"), max_length=5000)
            duration_ms = _duration_ms(data.get("duration_ms"))
            status_value = _text(data.get("verification_status") or "draft")
            if status_value not in TRACK_STATUSES:
                return _json_error("Неизвестный статус проверки")
            visibility_status = _text(data.get("visibility_status") or "private")
            if visibility_status not in {"private", "public"}:
                return _json_error("Неизвестный режим видимости")
            if visibility_status == "public" and status_value != "verified":
                return _json_error("Публично опубликовать можно только проверенный трек")
            artists_update = "artists" in data
            raw_artists = data.get("artists") if artists_update else None
            if artists_update and not isinstance(raw_artists, list):
                return _json_error("artists должен быть списком")
            artist_id = data.get("artist_id") if not artists_update else None
            artist_id = int(artist_id) if artist_id not in (None, "") else None
            genre_ids = data.get("genre_ids", [])
            if not isinstance(genre_ids, list):
                return _json_error("genre_ids должен быть списком")
            genre_ids = list(dict.fromkeys(int(x) for x in genre_ids))
            primary_genre_id = data.get("primary_genre_id")
            primary_genre_id = int(primary_genre_id) if primary_genre_id not in (None, "") else None
            if primary_genre_id is not None and primary_genre_id not in genre_ids:
                return _json_error("Основной жанр должен присутствовать в списке жанров")
            artwork_url = _text(data.get("artwork_url"), max_length=2000)
            if artwork_url:
                artwork_url = _https_url(artwork_url)
            artwork_rights_status = _text(data.get("artwork_rights_status") or "unknown")
            if artwork_rights_status not in ARTWORK_RIGHTS_STATUSES:
                return _json_error("Неизвестный статус прав на обложку")
            public_id = str(uuid.uuid4())
            with connect() as conn:
                if artist_id is not None and not conn.execute("SELECT 1 FROM artists WHERE id=?", (artist_id,)).fetchone():
                    return _json_error("Исполнитель не найден")
                if genre_ids:
                    placeholders = ",".join("?" for _ in genre_ids)
                    found = conn.execute(f"SELECT COUNT(*) FROM genres WHERE id IN ({placeholders})", genre_ids).fetchone()[0]
                    if found != len(genre_ids):
                        return _json_error("Один из жанров не найден")
                cursor = conn.execute(
                    """INSERT INTO tracks
                       (public_id, title, version_label, version_type, duration_ms, notes,
                        verification_status, visibility_status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (public_id, title, version_label, version_type, duration_ms, notes,
                     status_value, visibility_status),
                )
                track_id = int(cursor.lastrowid)
                if artists_update:
                    resolved_artists = _resolve_track_artists(conn, raw_artists, str(g.telegram_user_id))
                    for artist in resolved_artists:
                        conn.execute(
                            "INSERT INTO track_artists (track_id, artist_id, role, position) VALUES (?, ?, ?, ?)",
                            (track_id, artist["id"], artist["role"], artist["position"]),
                        )
                    if resolved_artists:
                        _record_edit(conn, "track", track_id, "artists", None,
                                     [(a["id"], a["role"]) for a in resolved_artists],
                                     str(g.telegram_user_id))
                elif artist_id is not None:
                    conn.execute("INSERT INTO track_artists (track_id, artist_id, role) VALUES (?, ?, 'primary')",
                                 (track_id, artist_id))
                    _record_edit(conn, "track", track_id, "primary_artist_id", None, artist_id, str(g.telegram_user_id))
                for genre_id in genre_ids:
                    conn.execute("INSERT INTO track_genres (track_id, genre_id, is_primary) VALUES (?, ?, ?)",
                                 (track_id, genre_id, 1 if genre_id == primary_genre_id else 0))
                if artwork_url:
                    artwork_id = int(conn.execute(
                        "INSERT INTO artwork_assets (public_id, source_url, rights_status) VALUES (?, ?, ?)",
                        (str(uuid.uuid4()), artwork_url, artwork_rights_status),
                    ).lastrowid)
                    conn.execute("INSERT INTO track_artworks (track_id, artwork_id, is_primary, manually_set) VALUES (?, ?, 1, 1)",
                                 (track_id, artwork_id))
                    _record_edit(conn, "track", track_id, "artwork_url", None, artwork_url, str(g.telegram_user_id))
                _record_edit(conn, "track", track_id, "title", None, title, str(g.telegram_user_id))
                if version_label:
                    _record_edit(conn, "track", track_id, "version_label", None, version_label, str(g.telegram_user_id))
                if notes:
                    _record_edit(conn, "track", track_id, "notes", None, notes, str(g.telegram_user_id))
                if genre_ids:
                    _record_edit(conn, "track", track_id, "genre_ids", None, sorted(genre_ids), str(g.telegram_user_id))
            return jsonify({"status": "ok", "id": track_id, "public_id": public_id}), 201
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog track creation failed")
            return _json_error("Не удалось создать трек", 500)

    @bp.put("/api/catalog/admin/tracks/<public_id>")
    @admin_required
    def update_track(public_id: str):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_error("Ожидается JSON-объект")
        try:
            artists_update = "artists" in data
            raw_artists = data.get("artists") if artists_update else None
            if artists_update and not isinstance(raw_artists, list):
                return _json_error("artists должен быть списком")
            artist_update = "artist_id" in data and not artists_update
            artist_id = None
            if artist_update and data.get("artist_id") not in (None, ""):
                artist_id = int(data.get("artist_id"))

            genre_update = "genre_ids" in data
            genre_ids = []
            primary_genre_id = None
            if genre_update:
                raw_genres = data.get("genre_ids")
                if not isinstance(raw_genres, list):
                    return _json_error("genre_ids должен быть списком")
                genre_ids = list(dict.fromkeys(int(x) for x in raw_genres))
                primary_genre_id = data.get("primary_genre_id")
                primary_genre_id = int(primary_genre_id) if primary_genre_id not in (None, "") else None
                if primary_genre_id is not None and primary_genre_id not in genre_ids:
                    return _json_error("Основной жанр должен присутствовать в списке жанров")

            artwork_update = "artwork_url" in data
            artwork_url = _text(data.get("artwork_url"), max_length=2000) if artwork_update else None
            if artwork_url:
                artwork_url = _https_url(artwork_url)
            artwork_rights_update = "artwork_rights_status" in data
            artwork_rights_status = (
                _text(data.get("artwork_rights_status") or "unknown")
                if artwork_rights_update else None
            )
            if artwork_rights_update and artwork_rights_status not in ARTWORK_RIGHTS_STATUSES:
                return _json_error("Неизвестный статус прав на обложку")

            with connect() as conn:
                row = conn.execute("SELECT * FROM tracks WHERE public_id=?", (public_id,)).fetchone()
                if not row:
                    return _json_error("Трек не найден", 404)
                track_id = int(row["id"])

                # Validate all referenced entities before changing any rows.
                if artist_update and artist_id is not None and not conn.execute(
                    "SELECT 1 FROM artists WHERE id=?", (artist_id,)
                ).fetchone():
                    return _json_error("Исполнитель не найден")
                if genre_update and genre_ids:
                    placeholders = ",".join("?" for _ in genre_ids)
                    found = conn.execute(
                        f"SELECT COUNT(*) FROM genres WHERE id IN ({placeholders})", genre_ids
                    ).fetchone()[0]
                    if found != len(genre_ids):
                        return _json_error("Один из жанров не найден")

                updates = {}
                if "title" in data:
                    updates["title"] = _text(data["title"], required=True, max_length=300)
                if "version_label" in data:
                    updates["version_label"] = _text(data["version_label"], max_length=200)
                if "version_type" in data:
                    value = _text(data["version_type"] or "original")
                    if value not in TRACK_VERSION_TYPES:
                        return _json_error("Неизвестный тип версии трека")
                    updates["version_type"] = value
                if "duration_ms" in data:
                    updates["duration_ms"] = _duration_ms(data["duration_ms"])
                if "notes" in data:
                    updates["notes"] = _text(data["notes"], max_length=5000)
                if "verification_status" in data:
                    value = _text(data["verification_status"])
                    if value not in TRACK_STATUSES:
                        return _json_error("Неизвестный статус проверки")
                    updates["verification_status"] = value
                if "visibility_status" in data:
                    value = _text(data["visibility_status"])
                    if value not in {"private", "public"}:
                        return _json_error("Неизвестный режим видимости")
                    updates["visibility_status"] = value

                effective_verification = updates.get("verification_status", row["verification_status"])
                effective_visibility = updates.get("visibility_status", row["visibility_status"])
                if effective_visibility == "public" and effective_verification != "verified":
                    if updates.get("visibility_status") == "public":
                        return _json_error("Публично опубликовать можно только проверенный трек")
                    # An item that is moved back into review is removed from public
                    # search automatically, with the visibility change recorded.
                    updates["visibility_status"] = "private"

                for field, new_value in updates.items():
                    _record_edit(conn, "track", track_id, field, row[field], new_value, str(g.telegram_user_id))
                if updates:
                    assignments = ", ".join(f"{field}=?" for field in updates)
                    conn.execute(f"UPDATE tracks SET {assignments}, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?",
                                 (*updates.values(), track_id))

                if artists_update:
                    resolved_artists = _resolve_track_artists(conn, raw_artists, str(g.telegram_user_id))
                    old_artists = [
                        (int(x["artist_id"]), x["role"], int(x["position"]))
                        for x in conn.execute(
                            "SELECT artist_id, role, position FROM track_artists WHERE track_id=? ORDER BY position, role",
                            (track_id,),
                        )
                    ]
                    new_artists = [(a["id"], a["role"], a["position"]) for a in resolved_artists]
                    if old_artists != new_artists:
                        _record_edit(conn, "track", track_id, "artists", old_artists, new_artists,
                                     str(g.telegram_user_id))
                        conn.execute("DELETE FROM track_artists WHERE track_id=?", (track_id,))
                        for artist in resolved_artists:
                            conn.execute(
                                "INSERT INTO track_artists (track_id, artist_id, role, position) VALUES (?, ?, ?, ?)",
                                (track_id, artist["id"], artist["role"], artist["position"]),
                            )
                elif artist_update:
                    previous = conn.execute("SELECT artist_id FROM track_artists WHERE track_id=? AND role='primary'", (track_id,)).fetchone()
                    old_artist_id = previous["artist_id"] if previous else None
                    if old_artist_id != artist_id:
                        _record_edit(conn, "track", track_id, "primary_artist_id", old_artist_id, artist_id, str(g.telegram_user_id))
                        conn.execute("DELETE FROM track_artists WHERE track_id=? AND role='primary'", (track_id,))
                        if artist_id is not None:
                            conn.execute("INSERT INTO track_artists (track_id, artist_id, role) VALUES (?, ?, 'primary')",
                                         (track_id, artist_id))

                if genre_update:
                    old_genres = {
                        int(x["genre_id"]): int(x["is_primary"])
                        for x in conn.execute("SELECT genre_id, is_primary FROM track_genres WHERE track_id=?", (track_id,))
                    }
                    new_genres = {genre_id: (1 if genre_id == primary_genre_id else 0) for genre_id in genre_ids}
                    if old_genres != new_genres:
                        _record_edit(conn, "track", track_id, "genres", old_genres, new_genres, str(g.telegram_user_id))
                        conn.execute("DELETE FROM track_genres WHERE track_id=?", (track_id,))
                        for genre_id in genre_ids:
                            conn.execute("INSERT INTO track_genres (track_id, genre_id, is_primary) VALUES (?, ?, ?)",
                                         (track_id, genre_id, 1 if genre_id == primary_genre_id else 0))

                if artwork_update:
                    existing = conn.execute(
                        """SELECT aa.id, aa.source_url, aa.rights_status FROM track_artworks ta
                           JOIN artwork_assets aa ON aa.id=ta.artwork_id
                           WHERE ta.track_id=? AND ta.is_primary=1 LIMIT 1""", (track_id,)
                    ).fetchone()
                    old_artwork_url = existing["source_url"] if existing else None
                    if artwork_url:
                        _record_edit(conn, "track", track_id, "artwork_url", old_artwork_url, artwork_url, str(g.telegram_user_id))
                        if existing:
                            artwork_id = int(existing["id"])
                            conn.execute("UPDATE artwork_assets SET source_url=?, rights_status=? WHERE id=?",
                                         (artwork_url, artwork_rights_status or "unknown", artwork_id))
                            if existing["rights_status"] != (artwork_rights_status or "unknown"):
                                _record_edit(conn, "artwork", artwork_id, "rights_status",
                                             existing["rights_status"], artwork_rights_status or "unknown",
                                             str(g.telegram_user_id))
                            conn.execute("UPDATE track_artworks SET manually_set=1 WHERE track_id=? AND artwork_id=?",
                                         (track_id, artwork_id))
                        else:
                            artwork_id = int(conn.execute(
                                "INSERT INTO artwork_assets (public_id, source_url, rights_status) VALUES (?, ?, ?)",
                                (str(uuid.uuid4()), artwork_url, artwork_rights_status or "unknown"),
                            ).lastrowid)
                            conn.execute("INSERT INTO track_artworks (track_id, artwork_id, is_primary, manually_set) VALUES (?, ?, 1, 1)",
                                         (track_id, artwork_id))
                    elif existing:
                        _record_edit(conn, "track", track_id, "artwork_url", old_artwork_url, None, str(g.telegram_user_id))
                        artwork_id = int(existing["id"])
                        conn.execute("DELETE FROM track_artworks WHERE track_id=? AND artwork_id=?", (track_id, artwork_id))
                        conn.execute(
                            """DELETE FROM artwork_assets WHERE id=?
                               AND NOT EXISTS (SELECT 1 FROM release_artworks WHERE artwork_id=?)
                               AND NOT EXISTS (SELECT 1 FROM artist_images WHERE artwork_id=?)
                               AND NOT EXISTS (SELECT 1 FROM track_artworks WHERE artwork_id=?)""",
                            (artwork_id, artwork_id, artwork_id, artwork_id),
                        )
                elif artwork_rights_update:
                    existing = conn.execute(
                        """SELECT aa.id, aa.rights_status FROM track_artworks ta
                           JOIN artwork_assets aa ON aa.id=ta.artwork_id
                           WHERE ta.track_id=? AND ta.is_primary=1 LIMIT 1""",
                        (track_id,),
                    ).fetchone()
                    if existing and existing["rights_status"] != artwork_rights_status:
                        artwork_id = int(existing["id"])
                        _record_edit(conn, "artwork", artwork_id, "rights_status",
                                     existing["rights_status"], artwork_rights_status,
                                     str(g.telegram_user_id))
                        conn.execute(
                            "UPDATE artwork_assets SET rights_status=? WHERE id=?",
                            (artwork_rights_status, artwork_id),
                        )
                return jsonify({"status": "ok", "public_id": public_id})
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog track update failed")
            return _json_error("Не удалось сохранить изменения трека", 500)

    @bp.delete("/api/catalog/admin/tracks/<public_id>")
    @admin_required
    def delete_track(public_id: str):
        """Delete a duplicate catalog track without leaving dangling catalog links."""
        try:
            with connect() as conn:
                row = conn.execute(
                    "SELECT id, title FROM tracks WHERE public_id=?", (public_id,)
                ).fetchone()
                if not row:
                    return _json_error("Трек не найден", 404)

                track_id = int(row["id"])
                release_count = int(conn.execute(
                    "SELECT COUNT(*) FROM release_tracks WHERE track_id=?", (track_id,)
                ).fetchone()[0])
                if release_count:
                    return _json_error(
                        "Нельзя удалить трек: он уже входит в релиз. "
                        "Сначала отвяжите его от состава релиза.",
                        409,
                    )

                actor_id = str(g.telegram_user_id)
                _record_edit(
                    conn, "track", track_id, "deleted",
                    {"public_id": public_id, "title": row["title"]}, None, actor_id
                )
                conn.execute(
                    "DELETE FROM catalog_notes WHERE entity_type='track' AND entity_id=?",
                    (track_id,),
                )
                conn.execute(
                    "DELETE FROM entity_slugs WHERE entity_type='track' AND entity_id=?",
                    (track_id,),
                )
                conn.execute(
                    "DELETE FROM metadata_provenance WHERE entity_type='track' AND entity_id=?",
                    (track_id,),
                )
                deleted = conn.execute("DELETE FROM tracks WHERE id=?", (track_id,))
                if deleted.rowcount != 1:
                    return _json_error("Не удалось удалить трек", 500)

            return jsonify({"status": "ok", "public_id": public_id, "deleted": True})
        except Exception:
            current_app.logger.exception("Catalog track deletion failed")
            return _json_error("Не удалось удалить трек из каталога", 500)

    return bp
