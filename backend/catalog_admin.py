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
RELEASE_TYPES = {"album", "ep", "single", "compilation", "mixtape", "soundtrack", "other"}
RELEASE_DATE_PRECISIONS = {"year", "month", "day", "unknown"}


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


def _release_artist_ids(conn, raw_artist_ids):
    if not isinstance(raw_artist_ids, list):
        raise ValueError("artists должен быть списком ID исполнителей")
    if len(raw_artist_ids) > 20:
        raise ValueError("У релиза может быть не более 20 исполнителей")
    result = []
    seen = set()
    for raw_id in raw_artist_ids:
        artist_id = int(raw_id)
        if artist_id <= 0 or artist_id in seen:
            continue
        if not conn.execute("SELECT 1 FROM artists WHERE id=?", (artist_id,)).fetchone():
            raise ValueError("Один из исполнителей релиза не найден")
        seen.add(artist_id)
        result.append(artist_id)
    return result


def _release_track_rows(conn, raw_tracks):
    if not isinstance(raw_tracks, list):
        raise ValueError("tracks должен быть списком композиций")
    if len(raw_tracks) > 500:
        raise ValueError("В релизе не может быть больше 500 треков")
    result = []
    seen = set()
    for index, item in enumerate(raw_tracks, start=1):
        if not isinstance(item, dict):
            raise ValueError("Некорректная запись трека в релизе")
        public_id = _text(item.get("public_id"), required=True, max_length=80)
        track = conn.execute(
            "SELECT id, title FROM tracks WHERE public_id=?", (public_id,)
        ).fetchone()
        if not track:
            raise ValueError("Трек {} не найден в каталоге".format(public_id))
        disc_number = int(item.get("disc_number") or 1)
        track_number = int(item.get("track_number") or index)
        if disc_number < 1 or track_number < 1:
            raise ValueError("Номер диска и трека должен быть положительным")
        position = (disc_number, track_number)
        if position in seen:
            raise ValueError("В релизе повторяется позиция диска/трека")
        seen.add(position)
        result.append({
            "id": int(track["id"]),
            "public_id": public_id,
            "title": track["title"],
            "disc_number": disc_number,
            "track_number": track_number,
            "track_title_override": _text(item.get("title_override"), max_length=300),
        })
    return result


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

    @bp.get("/api/catalog/admin/artist-lookup")
    @admin_required
    def lookup_artist_profile():
        """Return reviewable artist metadata suggestions from MusicBrainz, Deezer and Apple."""
        query = (request.args.get("q") or "").strip()[:160]
        if len(query) < 2:
            return _json_error("Введи не менее двух символов", 400)

        import requests
        from .catalog_metadata_providers import (
            ITUNES_SEARCH_URL,
            MUSICBRAINZ_ARTIST_URL,
            MUSICBRAINZ_USER_AGENT,
            _get_json,
            _musicbrainz_artist_profile,
            _normalized,
            ProviderUnavailable,
        )

        session = requests.Session()
        provider_errors = []
        profile = None
        deezer_artist = None
        apple_artist = None
        try:
            with connect() as conn:
                try:
                    mb_payload = _get_json(
                        conn,
                        provider="musicbrainz",
                        url=MUSICBRAINZ_ARTIST_URL,
                        params={
                            "query": 'artist:"{}"'.format(query.replace('"', "")),
                            "fmt": "json",
                            "limit": 20,
                        },
                        session=session,
                        headers={"User-Agent": MUSICBRAINZ_USER_AGENT, "Accept": "application/json"},
                        interval_seconds=1.05,
                        cache_ttl_seconds=90 * 24 * 60 * 60,
                    )
                    mb_matches = {
                        str(item.get("id")): item
                        for item in (mb_payload.get("artists") or [])
                        if isinstance(item, dict)
                        and item.get("id")
                        and _normalized(item.get("name")) == _normalized(query)
                    }
                    if len(mb_matches) == 1:
                        candidate = next(iter(mb_matches.values()))
                        profile = _musicbrainz_artist_profile(
                            conn,
                            {"id": str(candidate["id"]), "name": str(candidate.get("name") or query)},
                            session=session,
                        )
                except (ProviderUnavailable, requests.RequestException):
                    provider_errors.append("MusicBrainz")

                try:
                    deezer_payload = _get_json(
                        conn,
                        provider="deezer",
                        url="https://api.deezer.com/search/artist",
                        params={"q": query, "limit": 25},
                        session=session,
                        headers={"Accept": "application/json"},
                        interval_seconds=0.25,
                        cache_ttl_seconds=30 * 24 * 60 * 60,
                    )
                    deezer_matches = {
                        str(item.get("id")): item
                        for item in (deezer_payload.get("data") or [])
                        if isinstance(item, dict)
                        and item.get("id")
                        and _normalized(item.get("name")) == _normalized(query)
                    }
                    deezer_artist = next(iter(deezer_matches.values())) if len(deezer_matches) == 1 else None
                except (ProviderUnavailable, requests.RequestException):
                    provider_errors.append("Deezer")

                try:
                    apple_payload = _get_json(
                        conn,
                        provider="apple_itunes_artist",
                        url=ITUNES_SEARCH_URL,
                        params={"term": query, "entity": "musicArtist", "limit": 25, "country": "US"},
                        session=session,
                        headers={"Accept": "application/json", "User-Agent": "FXMusicPlayer/0.1"},
                        interval_seconds=0.25,
                        cache_ttl_seconds=30 * 24 * 60 * 60,
                    )
                    apple_matches = {
                        str(item.get("artistId")): item
                        for item in (apple_payload.get("results") or [])
                        if isinstance(item, dict)
                        and item.get("artistId")
                        and _normalized(item.get("artistName")) == _normalized(query)
                    }
                    apple_artist = next(iter(apple_matches.values())) if len(apple_matches) == 1 else None
                except (ProviderUnavailable, requests.RequestException):
                    provider_errors.append("Apple Music")

            if not profile and not deezer_artist and not apple_artist:
                if provider_errors:
                    raise ProviderUnavailable("ARTIST_METADATA_PROVIDERS_UNAVAILABLE")
                return _json_error("Не нашёл точного совпадения. Карточку можно заполнить вручную.", 404)

            profile = profile or {}
            name = str(profile.get("name") or (deezer_artist or {}).get("name") or
                       (apple_artist or {}).get("artistName") or query).strip()
            type_value = str(profile.get("type") or "").casefold()
            artist_type = (
                "person" if type_value in {"person", "character"}
                else "group" if type_value in {"group", "orchestra"}
                else "project" if type_value in {"choir", "ensamble", "ensemble"}
                else "unknown"
            )
            external_ids = []

            def add_link(provider, external_id, url):
                external_id = str(external_id or "").strip()
                url = str(url or "").strip()
                if external_id and url.startswith("https://") and not any(
                    x["provider"] == provider and x["external_id"] == external_id
                    for x in external_ids
                ):
                    external_ids.append({
                        "provider": str(provider)[:80],
                        "external_id": external_id[:200],
                        "external_url": url[:2000],
                        "match_status": "suggested",
                    })

            musicbrainz_id = str(profile.get("musicbrainz_id") or "").strip()
            if musicbrainz_id:
                add_link("MusicBrainz", musicbrainz_id, profile.get("musicbrainz_url"))
            if apple_artist:
                apple_id = str(apple_artist.get("artistId") or "")
                add_link(
                    "Apple Music",
                    apple_id,
                    apple_artist.get("artistLinkUrl") or apple_artist.get("artistViewUrl"),
                )
            if deezer_artist:
                deezer_id = str(deezer_artist.get("id") or "")
                add_link("Deezer", deezer_id, deezer_artist.get("link"))

            for relation in profile.get("links", []) if isinstance(profile.get("links"), list) else []:
                if not isinstance(relation, dict):
                    continue
                relation_url = str(relation.get("url") or "").strip()
                relation_type = str(relation.get("type") or "external").strip()
                add_link("MusicBrainz · " + relation_type, relation_url, relation_url)

            image_url = str(
                (deezer_artist or {}).get("picture_xl") or
                (deezer_artist or {}).get("picture_big") or ""
            ).strip()
            response_item = {
                "name": name[:200],
                "sort_name": str(profile.get("sort_name") or name)[:300],
                "artist_type": artist_type,
                "disambiguation": str(profile.get("disambiguation") or "")[:300],
                "description": "",
                "country_code": str(profile.get("country_code") or "").upper()[:2],
                "begin_date": str(profile.get("begin_date") or "")[:20],
                "end_date": str(profile.get("end_date") or "")[:20],
                "image_url": image_url if image_url.startswith("https://") else "",
                "image_rights_status": "unknown",
                "external_ids": external_ids[:80],
                "aliases": profile.get("aliases") or [],
                "genres": profile.get("genres") or [],
                "confidence": "musicbrainz_exact" if musicbrainz_id else "exact_name",
                "sources_found": [
                    label for label, present in (
                        ("MusicBrainz", bool(musicbrainz_id)),
                        ("Apple Music", bool(apple_artist)),
                        ("Deezer", bool(deezer_artist)),
                    ) if present
                ],
            }
            return jsonify({"status": "ok", "item": response_item})
        except Exception as exc:
            current_app.logger.exception("Artist metadata lookup failed")
            message = "Не удалось получить сведения об исполнителе"
            try:
                from .catalog_metadata_providers import ProviderUnavailable
                if isinstance(exc, ProviderUnavailable):
                    message = "Музыкальные каталоги временно не отвечают. Попробуй ещё раз позже."
            except Exception:
                pass
            return _json_error(message, 502)
        finally:
            session.close()

    @bp.get("/api/catalog/admin/artists")
    @admin_required
    def list_artists():
        query = (request.args.get("q") or "").strip()[:120]
        like = f"%{query}%"
        try:
            with connect() as conn:
                rows = conn.execute(
                    """SELECT a.id, a.public_id, a.name, a.artist_type, a.verification_status,
                              a.visibility_status, a.country_code, a.begin_date,
                              (SELECT asset.source_url
                                 FROM artist_images image
                                 JOIN artwork_assets asset ON asset.id=image.artwork_id
                                WHERE image.artist_id=a.id AND image.is_primary=1
                                ORDER BY image.position, image.artwork_id DESC
                                LIMIT 1) AS image_url
                         FROM artists a
                        WHERE (?='' OR a.name LIKE ? COLLATE NOCASE
                          OR a.sort_name LIKE ? COLLATE NOCASE)
                        ORDER BY a.name COLLATE NOCASE LIMIT 100""",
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
            sort_name = _text(data.get("sort_name"), max_length=300)
            disambiguation = _text(data.get("disambiguation"), max_length=300)
            country_code = (_text(data.get("country_code"), max_length=2) or "").upper()
            if country_code and not re.fullmatch(r"[A-Z]{2}", country_code):
                return _json_error("Код страны должен состоять из двух букв")
            begin_date = _text(data.get("begin_date"), max_length=20)
            end_date = _text(data.get("end_date"), max_length=20)
            verification_status = _text(data.get("verification_status") or "needs_review")
            if verification_status not in TRACK_STATUSES:
                return _json_error("Неизвестный статус проверки исполнителя")
            visibility_status = _text(data.get("visibility_status") or "private")
            if visibility_status not in {"private", "public"}:
                return _json_error("Неизвестная видимость карточки исполнителя")
            if visibility_status == "public" and verification_status != "verified":
                return _json_error("Публично опубликовать можно только проверенного исполнителя")
            image_url = _text(data.get("image_url"), max_length=2000)
            if image_url:
                image_url = _https_url(image_url)
            image_rights = _text(data.get("image_rights_status") or "unknown")
            if image_rights not in ARTWORK_RIGHTS_STATUSES:
                return _json_error("Неизвестный статус прав на изображение")
            external_ids = data.get("external_ids", [])
            if not isinstance(external_ids, list) or len(external_ids) > 80:
                return _json_error("external_ids должен быть списком до 80 элементов")
            with connect() as conn:
                for item in external_ids:
                    if not isinstance(item, dict):
                        continue
                    provider = _text(item.get("provider"), required=True, max_length=80)
                    external_id = _text(item.get("external_id"), required=True, max_length=200)
                    conflict = conn.execute(
                        """SELECT a.name
                             FROM artist_external_ids link
                             JOIN artists a ON a.id=link.artist_id
                            WHERE link.provider=? AND link.external_id=?
                            LIMIT 1""",
                        (provider, external_id),
                    ).fetchone()
                    if conflict:
                        return _json_error(
                            "Источник {} уже связан с исполнителем «{}».".format(provider, conflict["name"]),
                            409,
                        )
                public_id = str(uuid.uuid4())
                cursor = conn.execute(
                    """INSERT INTO artists
                       (public_id, name, sort_name, artist_type, disambiguation, description,
                        country_code, begin_date, end_date, verification_status, visibility_status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (public_id, name, sort_name, artist_type, disambiguation, description,
                     country_code, begin_date, end_date, verification_status, visibility_status),
                )
                artist_id = int(cursor.lastrowid)
                _record_edit(conn, "artist", artist_id, "name", None, name, str(g.telegram_user_id))
                if description:
                    _record_edit(conn, "artist", artist_id, "description", None, description, str(g.telegram_user_id))
                if image_url:
                    artwork_id = int(conn.execute(
                        "INSERT INTO artwork_assets (public_id, source_url, rights_status) VALUES (?, ?, ?)",
                        (str(uuid.uuid4()), image_url, image_rights),
                    ).lastrowid)
                    conn.execute(
                        "INSERT INTO artist_images (artist_id, artwork_id, is_primary, manually_set) VALUES (?, ?, 1, 1)",
                        (artist_id, artwork_id),
                    )
                for item in external_ids:
                    if not isinstance(item, dict):
                        continue
                    provider = _text(item.get("provider"), required=True, max_length=80)
                    external_id = _text(item.get("external_id"), required=True, max_length=200)
                    external_url = _text(item.get("external_url"), max_length=2000)
                    if external_url:
                        external_url = _https_url(external_url)
                    match_status = _text(item.get("match_status") or "confirmed")
                    if match_status not in {"suggested", "confirmed", "rejected"}:
                        return _json_error("Некорректный статус внешней ссылки")
                    conn.execute(
                        """INSERT INTO artist_external_ids
                           (artist_id, provider, external_id, external_url, match_status)
                           VALUES (?, ?, ?, ?, ?)""",
                        (artist_id, provider, external_id, external_url, match_status),
                    )
            return jsonify({"status": "ok", "id": artist_id, "public_id": public_id}), 201
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog artist creation failed")
            return _json_error("Не удалось создать исполнителя", 500)

    @bp.get("/api/catalog/admin/artists/<public_id>")
    @admin_required
    def get_artist(public_id: str):
        try:
            with connect() as conn:
                row = conn.execute("SELECT * FROM artists WHERE public_id=?", (public_id,)).fetchone()
                if not row:
                    return _json_error("Исполнитель не найден", 404)
                artist = dict(row)
                image = conn.execute(
                    """SELECT aa.source_url, aa.rights_status FROM artist_images ai
                       JOIN artwork_assets aa ON aa.id=ai.artwork_id
                       WHERE ai.artist_id=? AND ai.is_primary=1 LIMIT 1""",
                    (row["id"],),
                ).fetchone()
                artist["image_url"] = image["source_url"] if image else ""
                artist["image_rights_status"] = image["rights_status"] if image else "unknown"
                artist["external_ids"] = [
                    dict(item) for item in conn.execute(
                        """SELECT provider, external_id, external_url, match_status
                           FROM artist_external_ids WHERE artist_id=? ORDER BY provider COLLATE NOCASE""",
                        (row["id"],),
                    ).fetchall()
                ]
            return jsonify({"status": "ok", "item": artist})
        except Exception:
            current_app.logger.exception("Catalog artist detail failed")
            return _json_error("Не удалось прочитать исполнителя", 500)

    @bp.put("/api/catalog/admin/artists/<public_id>")
    @admin_required
    def update_artist(public_id: str):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_error("Ожидается JSON-объект")
        try:
            updates = {}
            if "name" in data:
                updates["name"] = _text(data["name"], required=True, max_length=200)
            if "artist_type" in data:
                value = _text(data["artist_type"] or "unknown")
                if value not in ARTIST_TYPES:
                    return _json_error("Неизвестный тип исполнителя")
                updates["artist_type"] = value
            if "description" in data:
                updates["description"] = _text(data["description"], max_length=5000)
            if "sort_name" in data:
                updates["sort_name"] = _text(data["sort_name"], max_length=300)
            if "disambiguation" in data:
                updates["disambiguation"] = _text(data["disambiguation"], max_length=300)
            if "country_code" in data:
                country_code = (_text(data["country_code"], max_length=2) or "").upper()
                if country_code and not re.fullmatch(r"[A-Z]{2}", country_code):
                    return _json_error("Код страны должен состоять из двух букв")
                updates["country_code"] = country_code or None
            if "begin_date" in data:
                updates["begin_date"] = _text(data["begin_date"], max_length=20)
            if "end_date" in data:
                updates["end_date"] = _text(data["end_date"], max_length=20)
            if "verification_status" in data:
                value = _text(data["verification_status"])
                if value not in TRACK_STATUSES:
                    return _json_error("Неизвестный статус проверки исполнителя")
                updates["verification_status"] = value
            if "visibility_status" in data:
                value = _text(data["visibility_status"])
                if value not in {"private", "public"}:
                    return _json_error("Неизвестная видимость карточки исполнителя")
                updates["visibility_status"] = value

            image_update = "image_url" in data
            image_url = _text(data.get("image_url"), max_length=2000) if image_update else None
            if image_url:
                image_url = _https_url(image_url)
            image_rights = _text(data.get("image_rights_status") or "unknown")
            if image_rights not in ARTWORK_RIGHTS_STATUSES:
                return _json_error("Неизвестный статус прав на изображение")
            external_update = "external_ids" in data
            external_ids = data.get("external_ids") if external_update else None
            if external_update and not isinstance(external_ids, list):
                return _json_error("external_ids должен быть списком")
            if external_update and len(external_ids) > 80:
                return _json_error("Слишком много внешних идентификаторов")

            with connect() as conn:
                row = conn.execute("SELECT * FROM artists WHERE public_id=?", (public_id,)).fetchone()
                if not row:
                    return _json_error("Исполнитель не найден", 404)
                if external_update:
                    for item in external_ids:
                        if not isinstance(item, dict):
                            continue
                        provider = _text(item.get("provider"), required=True, max_length=80)
                        external_id = _text(item.get("external_id"), required=True, max_length=200)
                        conflict = conn.execute(
                            """SELECT a.name
                                 FROM artist_external_ids link
                                 JOIN artists a ON a.id=link.artist_id
                                WHERE link.provider=? AND link.external_id=? AND link.artist_id<>?
                                LIMIT 1""",
                            (provider, external_id, int(row["id"])),
                        ).fetchone()
                        if conflict:
                            return _json_error(
                                "Источник {} уже связан с исполнителем «{}».".format(provider, conflict["name"]),
                                409,
                            )
                effective_verification = updates.get("verification_status", row["verification_status"])
                effective_visibility = updates.get("visibility_status", row["visibility_status"])
                if effective_visibility == "public" and effective_verification != "verified":
                    if updates.get("visibility_status") == "public":
                        return _json_error("Публично опубликовать можно только проверенного исполнителя")
                    updates["visibility_status"] = "private"

                for field, value in updates.items():
                    _record_edit(conn, "artist", int(row["id"]), field, row[field], value, str(g.telegram_user_id))
                if updates:
                    assignments = ", ".join("{}=?".format(field) for field in updates)
                    conn.execute(
                        "UPDATE artists SET {}, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?".format(assignments),
                        (*updates.values(), int(row["id"])),
                    )

                if image_update:
                    current = conn.execute(
                        """SELECT aa.id, aa.source_url, aa.rights_status FROM artist_images ai
                           JOIN artwork_assets aa ON aa.id=ai.artwork_id
                           WHERE ai.artist_id=? AND ai.is_primary=1 LIMIT 1""",
                        (row["id"],),
                    ).fetchone()
                    if image_url:
                        if current:
                            artwork_id = int(current["id"])
                            conn.execute(
                                "UPDATE artwork_assets SET source_url=?, rights_status=? WHERE id=?",
                                (image_url, image_rights, artwork_id),
                            )
                            conn.execute(
                                "UPDATE artist_images SET manually_set=1 WHERE artist_id=? AND artwork_id=?",
                                (row["id"], artwork_id),
                            )
                        else:
                            artwork_id = int(conn.execute(
                                "INSERT INTO artwork_assets (public_id, source_url, rights_status) VALUES (?, ?, ?)",
                                (str(uuid.uuid4()), image_url, image_rights),
                            ).lastrowid)
                            conn.execute(
                                "INSERT INTO artist_images (artist_id, artwork_id, is_primary, manually_set) VALUES (?, ?, 1, 1)",
                                (row["id"], artwork_id),
                            )
                    elif current:
                        artwork_id = int(current["id"])
                        conn.execute("DELETE FROM artist_images WHERE artist_id=? AND artwork_id=?", (row["id"], artwork_id))
                        conn.execute(
                            """DELETE FROM artwork_assets WHERE id=?
                               AND NOT EXISTS (SELECT 1 FROM track_artworks WHERE artwork_id=?)
                               AND NOT EXISTS (SELECT 1 FROM release_artworks WHERE artwork_id=?)
                               AND NOT EXISTS (SELECT 1 FROM artist_images WHERE artwork_id=?)""",
                            (artwork_id, artwork_id, artwork_id, artwork_id),
                        )

                if external_update:
                    # The friendly editor submits the full visible source list.
                    # Legacy admin clients keep merge-only semantics unless they
                    # explicitly request replacement.
                    if data.get("replace_external_ids") is True:
                        conn.execute("DELETE FROM artist_external_ids WHERE artist_id=?", (row["id"],))
                    for item in external_ids:
                        if not isinstance(item, dict):
                            continue
                        provider = _text(item.get("provider"), required=True, max_length=80)
                        external_id = _text(item.get("external_id"), required=True, max_length=200)
                        external_url = _text(item.get("external_url"), max_length=2000)
                        if external_url:
                            external_url = _https_url(external_url)
                        match_status = _text(item.get("match_status") or "confirmed")
                        if match_status not in {"suggested", "confirmed", "rejected"}:
                            return _json_error("Некорректный статус внешней ссылки")
                        conn.execute(
                            """INSERT INTO artist_external_ids
                               (artist_id, provider, external_id, external_url, match_status)
                               VALUES (?, ?, ?, ?, ?)
                               ON CONFLICT(provider, external_id) DO UPDATE SET
                                   external_url=excluded.external_url,
                                   match_status=excluded.match_status
                               WHERE artist_external_ids.artist_id=excluded.artist_id""",
                            (row["id"], provider, external_id, external_url, match_status),
                        )
            return jsonify({"status": "ok", "public_id": public_id})
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog artist update failed")
            return _json_error("Не удалось сохранить исполнителя", 500)

    @bp.get("/api/catalog/admin/releases")
    @admin_required
    def list_releases():
        query = (request.args.get("q") or "").strip()[:120]
        like = f"%{query}%"
        try:
            with connect() as conn:
                rows = conn.execute(
                    """SELECT r.id, r.public_id, r.title, r.release_type, r.release_date,
                              r.verification_status, r.visibility_status,
                              (SELECT group_concat(name, ', ') FROM (
                                  SELECT a.name AS name FROM release_artists ra
                                  JOIN artists a ON a.id=ra.artist_id
                                  WHERE ra.release_id=r.id ORDER BY ra.position, a.name COLLATE NOCASE
                              )) AS artist_names,
                              (SELECT COUNT(*) FROM release_tracks rt WHERE rt.release_id=r.id) AS track_count
                         FROM releases r
                        WHERE (?='' OR r.title LIKE ? COLLATE NOCASE
                          OR EXISTS (SELECT 1 FROM release_artists ra JOIN artists a ON a.id=ra.artist_id
                                     WHERE ra.release_id=r.id AND a.name LIKE ? COLLATE NOCASE))
                        ORDER BY COALESCE(r.release_date,'') DESC, r.title COLLATE NOCASE
                        LIMIT 100""",
                    (query, like, like),
                ).fetchall()
            return jsonify({"status": "ok", "items": [dict(row) for row in rows]})
        except Exception:
            current_app.logger.exception("Catalog release list failed")
            return _json_error("Не удалось прочитать релизы", 500)

    @bp.post("/api/catalog/admin/releases")
    @admin_required
    def create_release():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_error("Ожидается JSON-объект")
        try:
            title = _text(data.get("title"), required=True, max_length=300)
            release_type = _text(data.get("release_type") or "other")
            if release_type not in RELEASE_TYPES:
                return _json_error("Неизвестный тип релиза")
            release_date = _text(data.get("release_date"), max_length=10)
            date_precision = _text(data.get("date_precision") or ("day" if release_date and len(release_date)==10 else "year" if release_date and len(release_date)==4 else "unknown"))
            if date_precision not in RELEASE_DATE_PRECISIONS:
                return _json_error("Некорректная точность даты релиза")
            verification_status = _text(data.get("verification_status") or "draft")
            if verification_status not in TRACK_STATUSES:
                return _json_error("Неизвестный статус проверки релиза")
            visibility_status = _text(data.get("visibility_status") or "private")
            if visibility_status not in {"private", "public"}:
                return _json_error("Неизвестная видимость релиза")
            if visibility_status == "public" and verification_status != "verified":
                return _json_error("Публично опубликовать можно только проверенный релиз")
            country_code = _text(data.get("country_code"), max_length=2)
            label = _text(data.get("label"), max_length=200)
            catalog_number = _text(data.get("catalog_number"), max_length=100)
            disambiguation = _text(data.get("disambiguation"), max_length=300)
            raw_artists = data.get("artist_ids", [])
            raw_tracks = data.get("tracks", [])
            external_ids = data.get("external_ids", [])
            if not isinstance(external_ids, list) or len(external_ids) > 20:
                return _json_error("external_ids должен быть списком до 20 элементов")
            artwork_url = _text(data.get("artwork_url"), max_length=2000)
            if artwork_url:
                artwork_url = _https_url(artwork_url)
            artwork_rights = _text(data.get("artwork_rights_status") or "unknown")
            if artwork_rights not in ARTWORK_RIGHTS_STATUSES:
                return _json_error("Неизвестный статус прав на обложку")
            public_id = str(uuid.uuid4())

            with connect() as conn:
                artist_ids = _release_artist_ids(conn, raw_artists)
                release_tracks = _release_track_rows(conn, raw_tracks)
                cursor = conn.execute(
                    """INSERT INTO releases
                       (public_id,title,release_type,release_date,date_precision,country_code,
                        label,catalog_number,disambiguation,verification_status,visibility_status)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (public_id,title,release_type,release_date,date_precision,country_code,
                     label,catalog_number,disambiguation,verification_status,visibility_status),
                )
                release_id = int(cursor.lastrowid)
                for position, artist_id in enumerate(artist_ids):
                    role = "primary" if position == 0 else "featured"
                    conn.execute(
                        "INSERT INTO release_artists (release_id,artist_id,role,position) VALUES (?,?,?,?)",
                        (release_id,artist_id,role,position),
                    )
                for item in release_tracks:
                    conn.execute(
                        """INSERT INTO release_tracks
                           (release_id,track_id,disc_number,track_number,track_title_override)
                           VALUES (?,?,?,?,?)""",
                        (release_id,item["id"],item["disc_number"],item["track_number"],item["track_title_override"]),
                    )
                if artwork_url:
                    artwork_id = int(conn.execute(
                        "INSERT INTO artwork_assets (public_id,source_url,rights_status) VALUES (?,?,?)",
                        (str(uuid.uuid4()),artwork_url,artwork_rights),
                    ).lastrowid)
                    conn.execute(
                        "INSERT INTO release_artworks (release_id,artwork_id,is_primary,manually_set) VALUES (?,?,1,1)",
                        (release_id,artwork_id),
                    )
                for item in external_ids:
                    if not isinstance(item, dict):
                        continue
                    provider = _text(item.get("provider"), required=True, max_length=80)
                    external_id = _text(item.get("external_id"), required=True, max_length=200)
                    external_url = _text(item.get("external_url"), max_length=2000)
                    if external_url:
                        external_url = _https_url(external_url)
                    match_status = _text(item.get("match_status") or "confirmed")
                    if match_status not in {"suggested", "confirmed", "rejected"}:
                        return _json_error("Некорректный статус внешнего ID релиза")
                    conn.execute(
                        """INSERT INTO release_external_ids
                           (release_id,provider,external_id,external_url,match_status)
                           VALUES (?,?,?,?,?)""",
                        (release_id,provider,external_id,external_url,match_status),
                    )
                _record_edit(conn,"release",release_id,"title",None,title,str(g.telegram_user_id))
            return jsonify({"status":"ok","id":release_id,"public_id":public_id}),201
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog release creation failed")
            return _json_error("Не удалось создать релиз",500)

    @bp.get("/api/catalog/admin/releases/<public_id>")
    @admin_required
    def get_release(public_id: str):
        try:
            with connect() as conn:
                row=conn.execute("SELECT * FROM releases WHERE public_id=?",(public_id,)).fetchone()
                if not row:
                    return _json_error("Релиз не найден",404)
                release=dict(row)
                release["artist_ids"]=[
                    int(item["artist_id"]) for item in conn.execute(
                        "SELECT artist_id FROM release_artists WHERE release_id=? ORDER BY position,role",
                        (row["id"],)
                    ).fetchall()
                ]
                release["artists"]=[
                    dict(item) for item in conn.execute(
                        """SELECT a.id,a.public_id,a.name,ra.role,ra.position
                           FROM release_artists ra JOIN artists a ON a.id=ra.artist_id
                           WHERE ra.release_id=? ORDER BY ra.position,ra.role""",
                        (row["id"],)
                    ).fetchall()
                ]
                release["tracks"]=[
                    dict(item) for item in conn.execute(
                        """SELECT t.public_id,t.title,rt.disc_number,rt.track_number,
                                  rt.track_title_override
                           FROM release_tracks rt JOIN tracks t ON t.id=rt.track_id
                           WHERE rt.release_id=? ORDER BY rt.disc_number,rt.track_number,rt.id""",
                        (row["id"],)
                    ).fetchall()
                ]
                release["external_ids"]=[
                    dict(item) for item in conn.execute(
                        """SELECT provider,external_id,external_url,match_status
                           FROM release_external_ids WHERE release_id=? ORDER BY provider COLLATE NOCASE""",
                        (row["id"],)
                    ).fetchall()
                ]
                image=conn.execute(
                    """SELECT aa.source_url,aa.rights_status FROM release_artworks ra
                       JOIN artwork_assets aa ON aa.id=ra.artwork_id
                       WHERE ra.release_id=? AND ra.is_primary=1 LIMIT 1""",
                    (row["id"],)
                ).fetchone()
                release["artwork_url"]=image["source_url"] if image else ""
                release["artwork_rights_status"]=image["rights_status"] if image else "unknown"
            return jsonify({"status":"ok","item":release})
        except Exception:
            current_app.logger.exception("Catalog release detail failed")
            return _json_error("Не удалось прочитать релиз",500)

    @bp.put("/api/catalog/admin/releases/<public_id>")
    @admin_required
    def update_release(public_id: str):
        data=request.get_json(silent=True)
        if not isinstance(data,dict):
            return _json_error("Ожидается JSON-объект")
        try:
            allowed_fields={
                "title":(300,True),"release_type":(40,True),"release_date":(10,False),
                "date_precision":(20,True),"country_code":(2,False),"label":(200,False),
                "catalog_number":(100,False),"disambiguation":(300,False),
            }
            updates={}
            for field,(maximum,required) in allowed_fields.items():
                if field in data:
                    updates[field]=_text(data[field],required=required,max_length=maximum)
            if "release_type" in updates and updates["release_type"] not in RELEASE_TYPES:
                return _json_error("Неизвестный тип релиза")
            if "date_precision" in updates and updates["date_precision"] not in RELEASE_DATE_PRECISIONS:
                return _json_error("Некорректная точность даты релиза")
            if "verification_status" in data:
                value=_text(data["verification_status"])
                if value not in TRACK_STATUSES:
                    return _json_error("Неизвестный статус проверки релиза")
                updates["verification_status"]=value
            if "visibility_status" in data:
                value=_text(data["visibility_status"])
                if value not in {"private","public"}:
                    return _json_error("Неизвестная видимость релиза")
                updates["visibility_status"]=value

            artist_update="artist_ids" in data
            track_update="tracks" in data
            external_update="external_ids" in data
            external_ids=data.get("external_ids") if external_update else []
            if external_update and (not isinstance(external_ids,list) or len(external_ids)>20):
                return _json_error("external_ids должен быть списком до 20 элементов")
            image_update="artwork_url" in data
            artwork_url=_text(data.get("artwork_url"),max_length=2000) if image_update else None
            if artwork_url:
                artwork_url=_https_url(artwork_url)
            artwork_rights=_text(data.get("artwork_rights_status") or "unknown")
            if artwork_rights not in ARTWORK_RIGHTS_STATUSES:
                return _json_error("Неизвестный статус прав на обложку")

            with connect() as conn:
                row=conn.execute("SELECT * FROM releases WHERE public_id=?",(public_id,)).fetchone()
                if not row:
                    return _json_error("Релиз не найден",404)
                effective_verification=updates.get("verification_status",row["verification_status"])
                effective_visibility=updates.get("visibility_status",row["visibility_status"])
                if effective_visibility=="public" and effective_verification!="verified":
                    if updates.get("visibility_status")=="public":
                        return _json_error("Публично опубликовать можно только проверенный релиз")
                    updates["visibility_status"]="private"

                if artist_update:
                    artist_ids=_release_artist_ids(conn,data["artist_ids"])
                if track_update:
                    release_tracks=_release_track_rows(conn,data["tracks"])

                for field,value in updates.items():
                    _record_edit(conn,"release",int(row["id"]),field,row[field],value,str(g.telegram_user_id))
                if updates:
                    assignments=", ".join("{}=?".format(field) for field in updates)
                    conn.execute(
                        "UPDATE releases SET {},updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=?".format(assignments),
                        (*updates.values(),int(row["id"]))
                    )

                if artist_update:
                    old=[int(x["artist_id"]) for x in conn.execute(
                        "SELECT artist_id FROM release_artists WHERE release_id=? ORDER BY position,role",(row["id"],)
                    ).fetchall()]
                    if old!=artist_ids:
                        conn.execute("DELETE FROM release_artists WHERE release_id=?",(row["id"],))
                        for position,artist_id in enumerate(artist_ids):
                            role="primary" if position==0 else "featured"
                            conn.execute(
                                "INSERT INTO release_artists (release_id,artist_id,role,position) VALUES (?,?,?,?)",
                                (row["id"],artist_id,role,position)
                            )

                if track_update:
                    conn.execute("DELETE FROM release_tracks WHERE release_id=?",(row["id"],))
                    for item in release_tracks:
                        conn.execute(
                            """INSERT INTO release_tracks
                               (release_id,track_id,disc_number,track_number,track_title_override)
                               VALUES (?,?,?,?,?)""",
                            (row["id"],item["id"],item["disc_number"],item["track_number"],item["track_title_override"])
                        )

                if external_update:
                    # Add/update submitted identifiers without deleting IDs
                    # that are not displayed in the compact release editor.
                    for item in external_ids:
                        if not isinstance(item, dict):
                            continue
                        provider = _text(item.get("provider"), required=True, max_length=80)
                        external_id = _text(item.get("external_id"), required=True, max_length=200)
                        external_url = _text(item.get("external_url"), max_length=2000)
                        if external_url:
                            external_url = _https_url(external_url)
                        match_status = _text(item.get("match_status") or "confirmed")
                        if match_status not in {"suggested", "confirmed", "rejected"}:
                            return _json_error("Некорректный статус внешнего ID релиза")
                        conn.execute(
                            """INSERT INTO release_external_ids
                               (release_id,provider,external_id,external_url,match_status)
                               VALUES (?,?,?,?,?)
                               ON CONFLICT(provider,external_id) DO UPDATE SET
                                   release_id=excluded.release_id,
                                   external_url=excluded.external_url,
                                   match_status=excluded.match_status""",
                            (row["id"],provider,external_id,external_url,match_status),
                        )

                if image_update:
                    current=conn.execute(
                        """SELECT aa.id FROM release_artworks ra JOIN artwork_assets aa ON aa.id=ra.artwork_id
                           WHERE ra.release_id=? AND ra.is_primary=1 LIMIT 1""",(row["id"],)
                    ).fetchone()
                    if artwork_url:
                        if current:
                            artwork_id=int(current["id"])
                            conn.execute("UPDATE artwork_assets SET source_url=?,rights_status=? WHERE id=?",
                                         (artwork_url,artwork_rights,artwork_id))
                        else:
                            artwork_id=int(conn.execute(
                                "INSERT INTO artwork_assets (public_id,source_url,rights_status) VALUES (?,?,?)",
                                (str(uuid.uuid4()),artwork_url,artwork_rights)
                            ).lastrowid)
                            conn.execute(
                                "INSERT INTO release_artworks (release_id,artwork_id,is_primary,manually_set) VALUES (?,?,1,1)",
                                (row["id"],artwork_id)
                            )
                    elif current:
                        artwork_id=int(current["id"])
                        conn.execute("DELETE FROM release_artworks WHERE release_id=? AND artwork_id=?",
                                     (row["id"],artwork_id))
                        conn.execute(
                            """DELETE FROM artwork_assets WHERE id=?
                               AND NOT EXISTS (SELECT 1 FROM track_artworks WHERE artwork_id=?)
                               AND NOT EXISTS (SELECT 1 FROM artist_images WHERE artwork_id=?)
                               AND NOT EXISTS (SELECT 1 FROM release_artworks WHERE artwork_id=?)""",
                            (artwork_id,artwork_id,artwork_id,artwork_id)
                        )
            return jsonify({"status":"ok","public_id":public_id})
        except (ValueError, TypeError) as exc:
            return _json_error(str(exc))
        except Exception:
            current_app.logger.exception("Catalog release update failed")
            return _json_error("Не удалось сохранить релиз",500)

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
