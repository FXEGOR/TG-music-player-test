#!/usr/bin/env python3
"""Import only one user's legacy Telegram audio rows into the FX catalog.

Safety properties:
- backups.db is opened read-only and is never modified.
- The source Telegram user ID is entered locally via a hidden prompt, never logged.
- The source group must match the confirmed 1,054 / 1,026 / 28 counts.
- Only tg_audio rows are considered; videos and other users/chats are excluded.
- Default mode is a read-only dry run. Writes require --apply and an explicit phrase.
- Every source row is idempotently identified by (provider, external_source_id).
- Existing tracks/artists are never overwritten; exact title+artist matches reuse a track.
- Ambiguous artist/track matches are sent to review instead of being guessed.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import unicodedata
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEGACY_DB = ROOT / "backups.db"
DEFAULT_CATALOG_DB = ROOT / "data" / "catalog.db"
EXPECTED_TOTAL = 1054
EXPECTED_AUDIO = 1026
EXPECTED_VIDEO = 28
SOURCE_PROVIDER = "fx_legacy_tg_media"
SOURCE_NAME = "legacy_tg_media_personal"
CONFIRM_PHRASE = "IMPORT-PERSONAL-FX-MEDIA"
TRACK_IMPORT_NOTE = (
    "Imported from the personal legacy FX Telegram media library. "
    "Release and version metadata have not yet been verified."
)
UNKNOWN_ARTIST_VALUES = {
    "", "telegram", "<unknown>", "unknown", "unknown artist",
    "неизвестен", "неизвестно", "без исполнителя", "n/a", "n.a.",
    "none", "null", "-",
}
UNKNOWN_ARTIST_NOTE = (
    "The legacy record did not contain a reliable artist credit. "
    "No artist entity was created; identify the performer during catalog review."
)


@dataclass
class PlannedRow:
    legacy_id: int
    title: str
    artist: str
    file_id: str
    cover_url: Optional[str]
    action: str
    note: str = ""
    artist_key: str = ""
    track_key: Tuple[str, str] = ("", "")
    artist_ref: Optional[int] = None
    track_ref: Optional[int] = None


def normalize_label(value: str) -> str:
    """Normalize only Unicode form, case, and whitespace; preserve punctuation."""
    return " ".join(unicodedata.normalize("NFKC", value or "").casefold().split())


def open_readonly(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise FileNotFoundError("Database file not found: {}".format(path))
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def open_catalog(path: Path, read_only: bool) -> sqlite3.Connection:
    if not path.is_file():
        raise FileNotFoundError("Catalog database not found. Open the FX Catalog Admin panel once first.")
    if path.name.casefold() == "backups.db":
        raise ValueError("Refusing to use backups.db as the catalog database.")
    if read_only:
        conn = open_readonly(path)
    else:
        conn = sqlite3.connect(str(path.resolve()), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def verify_catalog_schema(conn: sqlite3.Connection) -> None:
    row = conn.execute(
        "SELECT checksum FROM catalog_schema_migrations WHERE version=1"
    ).fetchone()
    if not row:
        raise RuntimeError("catalog.db does not have catalog schema v1. Stop; do not initialize it from this script.")
    required = {"artists", "tracks", "track_artists", "audio_sources", "artwork_assets",
                "track_artworks", "metadata_provenance", "catalog_import_batches", "catalog_import_rows"}
    present = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing = sorted(required - present)
    if missing:
        raise RuntimeError("Catalog schema is incomplete: " + ", ".join(missing))


def get_source_rows(legacy: sqlite3.Connection, source_user_id: str) -> Tuple[List[sqlite3.Row], Dict[str, int]]:
    # Confirm that this is a registered positive Telegram account, not a channel/chat ID.
    if not source_user_id.isascii() or not source_user_id.isdigit() or source_user_id.startswith("0"):
        raise ValueError("The ID must be a positive numeric Telegram user ID (not a channel/chat ID).")
    identity = legacy.execute(
        "SELECT 1 FROM user_identities WHERE provider='telegram' AND provider_user_id=? LIMIT 1",
        (source_user_id,),
    ).fetchone()
    if not identity:
        raise ValueError("This ID is not linked to a Telegram identity in the old FX database.")

    counts_row = legacy.execute(
        """SELECT COUNT(*) AS total,
                  SUM(CASE WHEN media_type='tg_audio' THEN 1 ELSE 0 END) AS audio,
                  SUM(CASE WHEN media_type='tg_video' THEN 1 ELSE 0 END) AS video
           FROM tg_media WHERE user_id=?""",
        (source_user_id,),
    ).fetchone()
    counts = {key: int(counts_row[key] or 0) for key in ("total", "audio", "video")}
    if counts != {"total": EXPECTED_TOTAL, "audio": EXPECTED_AUDIO, "video": EXPECTED_VIDEO}:
        raise ValueError(
            "Safety count check failed for the entered ID. Expected 1054 total / 1026 audio / 28 video; "
            "found {total} / {audio} / {video}. No import was performed.".format(**counts)
        )

    rows = legacy.execute(
        """SELECT id, media_type, title, artist, file_id, cover_url
           FROM tg_media
           WHERE user_id=? AND media_type='tg_audio'
           ORDER BY id""",
        (source_user_id,),
    ).fetchall()
    return rows, counts


def valid_https_url(value: Optional[str]) -> Optional[str]:
    raw = (value or "").strip()
    if not raw:
        return None
    parsed = urlsplit(raw)
    if parsed.scheme.casefold() != "https" or not parsed.netloc:
        return None
    return raw


def build_plan(rows: List[sqlite3.Row], catalog: sqlite3.Connection) -> List[PlannedRow]:
    artists: Dict[str, List[int]] = defaultdict(list)
    for row in catalog.execute("SELECT id, name FROM artists"):
        key = normalize_label(row["name"])
        if key:
            artists[key].append(int(row["id"]))

    tracks: Dict[Tuple[str, str], List[int]] = defaultdict(list)
    existing_track_sql = """
        SELECT t.id, t.title, a.name AS artist_name
        FROM tracks t
        JOIN track_artists ta ON ta.track_id=t.id AND ta.role='primary'
        JOIN artists a ON a.id=ta.artist_id
    """
    for row in catalog.execute(existing_track_sql):
        key = (normalize_label(row["title"]), normalize_label(row["artist_name"]))
        if key[0] and key[1]:
            tracks[key].append(int(row["id"]))

    existing_legacy_ids = {
        str(row[0]) for row in catalog.execute(
            "SELECT external_source_id FROM audio_sources WHERE source_type='telegram' AND provider=?",
            (SOURCE_PROVIDER,),
        ) if row[0] is not None
    }
    existing_file_ids: Dict[str, List[int]] = defaultdict(list)
    for row in catalog.execute(
        "SELECT telegram_file_id, track_id FROM audio_sources WHERE source_type='telegram' AND telegram_file_id IS NOT NULL"
    ):
        if row["telegram_file_id"]:
            existing_file_ids[str(row["telegram_file_id"])].append(int(row["track_id"]))

    next_temp_artist = -1
    next_temp_track = -1
    plan: List[PlannedRow] = []

    for source in rows:
        legacy_id = int(source["id"])
        title = (source["title"] or "").strip()
        artist = (source["artist"] or "").strip()
        file_id = (source["file_id"] or "").strip()
        artist_key = normalize_label(artist)
        artist_is_known = artist_key not in UNKNOWN_ARTIST_VALUES
        # Unknown credits are not safe deduplication keys. Keep each distinct
        # Telegram file as its own draft track until a curator identifies it.
        track_key = (
            (normalize_label(title), artist_key)
            if artist_is_known
            else (normalize_label(title), "__unknown_artist_file__:" + file_id)
        )
        cover_url = valid_https_url(source["cover_url"])

        if str(legacy_id) in existing_legacy_ids:
            plan.append(PlannedRow(legacy_id, title, artist, file_id, cover_url,
                                   "already_imported", "Legacy row already imported."))
            continue
        if not title or not file_id:
            plan.append(PlannedRow(legacy_id, title, artist, file_id, cover_url,
                                   "needs_review", "Missing title or Telegram file ID."))
            continue

        artist_ref: Optional[int] = None
        if artist_is_known:
            artist_matches = artists.get(artist_key, [])
            if len(artist_matches) > 1:
                plan.append(PlannedRow(legacy_id, title, artist, file_id, cover_url,
                                       "needs_review", "More than one catalog artist has this exact normalized name."))
                continue
            if artist_matches:
                artist_ref = artist_matches[0]
            else:
                artist_ref = next_temp_artist
                next_temp_artist -= 1
                artists[artist_key].append(artist_ref)

        track_matches = tracks.get(track_key, [])
        creates_new_track = False
        if len(track_matches) > 1:
            plan.append(PlannedRow(legacy_id, title, artist, file_id, cover_url,
                                   "needs_review", "More than one catalog track has this exact title and primary artist."))
            continue
        if track_matches:
            track_ref = track_matches[0]
        else:
            track_ref = next_temp_track
            next_temp_track -= 1
            tracks[track_key].append(track_ref)
            creates_new_track = True

        file_matches = existing_file_ids.get(file_id, [])
        if file_matches:
            if track_ref in file_matches:
                action = "duplicate_source"
                note = "This Telegram file is already attached to the matched track."
            else:
                action = "needs_review"
                note = "The same Telegram file ID is already attached to a different track."
            plan.append(PlannedRow(legacy_id, title, artist, file_id, cover_url,
                                   action, note, artist_key, track_key, artist_ref, track_ref))
            continue

        # Remember this file ID so duplicate rows within this same source set are not attached twice.
        existing_file_ids[file_id].append(track_ref)
        action = "create_track" if creates_new_track else "attach_source"
        plan.append(PlannedRow(legacy_id, title, artist, file_id, cover_url,
                               action, "", artist_key, track_key, artist_ref, track_ref))

    return plan


def summarize(plan: List[PlannedRow], counts: Dict[str, int]) -> Dict[str, int]:
    actions = Counter(row.action for row in plan)
    return {
        "source_total": counts["total"],
        "audio_rows": len(plan),
        "videos_excluded": counts["video"],
        "new_tracks": actions["create_track"],
        "sources_to_attach": actions["create_track"] + actions["attach_source"],
        "existing_tracks_to_reuse": actions["attach_source"],
        "already_imported": actions["already_imported"],
        "duplicate_sources": actions["duplicate_source"],
        "needs_review": actions["needs_review"],
        "new_artists": len({r.artist_key for r in plan if r.action == "create_track" and r.artist_ref is not None and r.artist_ref < 0}),
    }


def backup_catalog(path: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    backup_path = path.with_name(path.stem + ".pre_legacy_import_" + stamp + path.suffix)
    source = sqlite3.connect(str(path), timeout=30)
    target = sqlite3.connect(str(backup_path), timeout=30)
    try:
        source.backup(target)
        target.commit()
    finally:
        target.close()
        source.close()
    return backup_path


def record_provenance(conn: sqlite3.Connection, entity_type: str, entity_id: int,
                      field_name: str, source_name: str) -> None:
    conn.execute(
        """INSERT INTO metadata_provenance
           (entity_type, entity_id, field_name, source_type, source_name, confidence, verification_status)
           VALUES (?, ?, ?, 'import', ?, NULL, 'unverified')""",
        (entity_type, entity_id, field_name, source_name),
    )


def apply_plan(conn: sqlite3.Connection, plan: List[PlannedRow]) -> Dict[str, int]:
    batch = conn.execute(
        """INSERT INTO catalog_import_batches
           (source_name, source_file_name, status, total_rows, notes)
           VALUES (?, 'backups.db', 'processing', ?, ?)""",
        (SOURCE_NAME, len(plan), "Personal Telegram audio only; videos and other user/chat IDs excluded."),
    )
    batch_id = int(batch.lastrowid)
    artist_ids: Dict[int, int] = {}
    track_ids: Dict[int, int] = {}
    counters = Counter()

    for row in plan:
        status = "needs_review"
        target_track_id = None
        action = row.action
        artist_id: Optional[int] = None

        if action in ("create_track", "attach_source"):
            artist_ref = row.artist_ref
            if artist_ref is None:
                # Missing or placeholder artist credit is allowed only for a
                # new isolated draft track, never for a guessed track match.
                if action == "attach_source":
                    action = "needs_review"
            elif artist_ref < 0:
                if artist_ref not in artist_ids:
                    artist_cursor = conn.execute(
                        """INSERT INTO artists (public_id, name, artist_type, verification_status)
                           VALUES (?, ?, 'unknown', 'needs_review')""",
                        (str(uuid.uuid4()), row.artist),
                    )
                    artist_ids[artist_ref] = int(artist_cursor.lastrowid)
                    record_provenance(conn, "artist", artist_ids[artist_ref], "name", SOURCE_NAME)
                artist_id = artist_ids[artist_ref]
            else:
                artist_id = int(artist_ref)

            track_ref = row.track_ref
            if action == "create_track":
                notes = TRACK_IMPORT_NOTE
                if artist_id is None:
                    notes += " " + UNKNOWN_ARTIST_NOTE
                track_cursor = conn.execute(
                    """INSERT INTO tracks
                       (public_id, title, version_type, notes, verification_status)
                       VALUES (?, ?, 'other', ?, 'needs_review')""",
                    (str(uuid.uuid4()), row.title, notes),
                )
                target_track_id = int(track_cursor.lastrowid)
                track_ids[track_ref] = target_track_id
                if artist_id is not None:
                    conn.execute(
                        "INSERT INTO track_artists (track_id, artist_id, role, position) VALUES (?, ?, 'primary', 0)",
                        (target_track_id, artist_id),
                    )
                record_provenance(conn, "track", target_track_id, "title", SOURCE_NAME)
                if artist_id is not None:
                    record_provenance(conn, "track", target_track_id, "primary_artist", SOURCE_NAME)
                status = "imported"
                counters["new_tracks"] += 1
            else:
                target_track_id = track_ids.get(track_ref, track_ref if track_ref > 0 else None)
                if target_track_id is None:
                    action = "needs_review"
                else:
                    status = "matched"

            if action != "needs_review" and target_track_id is not None:
                conn.execute(
                    """INSERT INTO audio_sources
                       (public_id, track_id, source_type, provider, external_source_id,
                        telegram_file_id, availability_status, rights_status, rights_note)
                       VALUES (?, ?, 'telegram', ?, ?, ?, 'unknown', 'user_supplied', ?)""",
                    (str(uuid.uuid4()), target_track_id, SOURCE_PROVIDER, str(row.legacy_id), row.file_id,
                     "User-supplied media from the personal FX bot library; underlying usage rights not verified."),
                )
                if row.cover_url:
                    existing_art = conn.execute(
                        """SELECT 1 FROM track_artworks ta
                           JOIN artwork_assets aa ON aa.id=ta.artwork_id
                           WHERE ta.track_id=? AND ta.is_primary=1 LIMIT 1""",
                        (target_track_id,),
                    ).fetchone()
                    if not existing_art:
                        artwork_id = int(conn.execute(
                            "INSERT INTO artwork_assets (public_id, source_url, rights_status) VALUES (?, ?, 'unknown')",
                            (str(uuid.uuid4()), row.cover_url),
                        ).lastrowid)
                        conn.execute(
                            "INSERT INTO track_artworks (track_id, artwork_id, is_primary, manually_set) VALUES (?, ?, 1, 0)",
                            (target_track_id, artwork_id),
                        )
                status = "imported" if status == "imported" else "matched"
                counters["sources_added"] += 1
            else:
                status = "needs_review"
                counters["needs_review"] += 1

        elif action == "already_imported":
            status = "matched"
            counters["already_imported"] += 1
        elif action == "duplicate_source":
            status = "matched"
            counters["duplicate_sources"] += 1
        else:
            status = "needs_review"
            counters["needs_review"] += 1

        raw_row = json.dumps(
            {"legacy_tg_media_id": row.legacy_id, "title": row.title,
             "artist": row.artist, "media_type": "tg_audio"},
            ensure_ascii=False, separators=(",", ":"),
        )
        conn.execute(
            """INSERT INTO catalog_import_rows
               (batch_id, row_number, raw_row_json, status, target_entity_type, target_entity_id, note)
               VALUES (?, ?, ?, ?, 'track', ?, ?)""",
            (batch_id, row.legacy_id, raw_row, status, target_track_id, row.note or None),
        )

    imported_sources = counters["sources_added"]
    rejected_rows = counters["needs_review"]
    final_status = "completed_with_errors" if rejected_rows else "completed"
    conn.execute(
        """UPDATE catalog_import_batches
           SET status=?, imported_rows=?, rejected_rows=?, completed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE id=?""",
        (final_status, imported_sources, rejected_rows, batch_id),
    )
    counters["batch_id"] = batch_id
    counters["imported_sources"] = imported_sources
    counters["rejected_rows"] = rejected_rows
    return dict(counters)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Safely import one personal Telegram media library into FX Catalog.")
    parser.add_argument("--legacy-db", type=Path, default=DEFAULT_LEGACY_DB,
                        help="Path to the old backups.db (read-only).")
    parser.add_argument("--catalog-db", type=Path, default=DEFAULT_CATALOG_DB,
                        help="Path to the separate FX data/catalog.db.")
    parser.add_argument("--apply", action="store_true", help="Commit the import. Default is dry-run only.")
    parser.add_argument("--confirm", default="", help="Must equal IMPORT-PERSONAL-FX-MEDIA together with --apply.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    legacy_path = args.legacy_db.expanduser().resolve()
    catalog_path = args.catalog_db.expanduser().resolve()
    if legacy_path == catalog_path or catalog_path.name.casefold() == "backups.db":
        print("ОШИБКА: старая и новая базы должны быть разными файлами.")
        return 2
    if args.apply and args.confirm != CONFIRM_PHRASE:
        print("Для записи нужны одновременно --apply и --confirm " + CONFIRM_PHRASE)
        return 2

    try:
        source_user_id = input(
            "Введи личный Telegram ID (цифры будут видны в этой консоли): "
        ).strip()
        if not source_user_id:
            raise ValueError("ID не введён.")
        print("Выбран Telegram ID: {}".format(source_user_id))
        confirmation_id = input(
            "Повтори тот же Telegram ID для подтверждения: "
        ).strip()
        if confirmation_id != source_user_id:
            raise ValueError("ID не совпадают. Импорт отменён; базы не изменялись.")

        legacy = open_readonly(legacy_path)
        try:
            rows, counts = get_source_rows(legacy, source_user_id)
        finally:
            legacy.close()

        catalog = open_catalog(catalog_path, read_only=not args.apply)
        try:
            verify_catalog_schema(catalog)
            plan = build_plan(rows, catalog)
            summary = summarize(plan, counts)
            print("\n=== ПРЕДВАРИТЕЛЬНЫЙ РЕЗУЛЬТАТ ===")
            print("Личная выборка: {} записей ({} аудио, {} видео).".format(
                counts["total"], counts["audio"], counts["video"]))
            print("Видео исключены: {}.".format(summary["videos_excluded"]))
            print("Новых карточек треков: {}.".format(summary["new_tracks"]))
            print("Новых карточек исполнителей: {}.".format(summary["new_artists"]))
            print("Аудиоисточников к добавлению: {}.".format(summary["sources_to_attach"]))
            print("Уже импортировано ранее: {}.".format(summary["already_imported"]))
            print("Повторных file_id, уже представленных в каталоге: {}.".format(summary["duplicate_sources"]))
            print("Требуют ручной проверки: {}.".format(summary["needs_review"]))

            if not args.apply:
                print("\nЭто только просмотр. Базы не изменялись.")
                print("Для фактического импорта повтори запуск с --apply --confirm " + CONFIRM_PHRASE)
                return 0

            if summary["needs_review"]:
                print("\nОШИБКА: есть неоднозначные строки. Сначала разберём их; импорт отменён целиком.")
                return 3

            catalog.close()
            backup_path = backup_catalog(catalog_path)
            print("Резервная копия catalog.db создана: {}".format(backup_path.name))
            catalog = open_catalog(catalog_path, read_only=False)
            verify_catalog_schema(catalog)
            try:
                catalog.execute("BEGIN IMMEDIATE")
                result = apply_plan(catalog, plan)
                catalog.commit()
            except Exception:
                catalog.rollback()
                raise
            print("\n=== ИМПОРТ ЗАВЕРШЁН ===")
            print("Пакет импорта: {}.".format(result["batch_id"]))
            print("Добавлено аудиоисточников: {}.".format(result["imported_sources"]))
            print("Создано новых карточек треков: {}.".format(result["new_tracks"]))
            print("Новых исполнителей: {}.".format(result["new_artists"]))
            print("Строк требуют проверки: {}.".format(result["needs_review"]))
            print("Старая backups.db не изменялась. Telegram ID и file_id в отчёт не выводились.")
            return 0
        finally:
            try:
                catalog.close()
            except Exception:
                pass
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        print("ОШИБКА: {}".format(exc))
        return 2


if __name__ == "__main__":
    sys.exit(main())
