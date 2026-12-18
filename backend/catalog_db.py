"""Safe initializer for the separate FX music catalog SQLite database."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union

PathLike = Union[str, os.PathLike]

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = PROJECT_ROOT / "database" / "catalog_schema_v1.sql"
PUBLICATION_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v2.sql"
INDEXER_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v3.sql"
PERSONAL_OVERRIDES_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v4.sql"
PROVIDER_ENRICHMENT_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v5.sql"
BACKFILL_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v6.sql"
ARTIST_METADATA_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v7.sql"
FEATURED_YOUTUBE_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v8.sql"
RECOMMENDED_YOUTUBE_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v9.sql"
POPULAR_ARTISTS_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v10.sql"
POPULAR_ARTISTS_QUEUE_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v11.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "catalog.db"
SCHEMA_VERSION = 11

MIGRATIONS = (
    (1, "catalog-core-v1", SCHEMA_PATH),
    (2, "catalog-public-visibility-v2", PUBLICATION_MIGRATION_PATH),
    (3, "catalog-audio-indexer-v3", INDEXER_MIGRATION_PATH),
    (4, "catalog-personal-media-overrides-v4", PERSONAL_OVERRIDES_MIGRATION_PATH),
    (5, "catalog-provider-metadata-enrichment-v5", PROVIDER_ENRICHMENT_MIGRATION_PATH),
    (6, "catalog-automatic-library-backfill-v6", BACKFILL_MIGRATION_PATH),
    (7, "catalog-provider-verified-artist-metadata-v7", ARTIST_METADATA_MIGRATION_PATH),
    (8, "catalog-featured-youtube-mix-channels-v8", FEATURED_YOUTUBE_MIGRATION_PATH),
    (9, "catalog-youtube-fx-recommendations-v9", RECOMMENDED_YOUTUBE_MIGRATION_PATH),
    (10, "catalog-popular-artists-featured-order-v10", POPULAR_ARTISTS_MIGRATION_PATH),
    (11, "catalog-popular-artists-background-queue-v11", POPULAR_ARTISTS_QUEUE_MIGRATION_PATH),
)


def _resolve_db_path(db_path: Optional[PathLike] = None) -> Path:
    configured = db_path or os.environ.get("FX_CATALOG_DB_PATH") or DEFAULT_DB_PATH
    path = Path(configured).expanduser().resolve()

    # Never allow the catalog initializer to point at the existing backup DB.
    if path.name.casefold() == "backups.db":
        raise ValueError("The FX catalog must use a separate catalog.db file, not backups.db.")

    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def connect_catalog_db(db_path: Optional[PathLike] = None) -> sqlite3.Connection:
    """Open the catalog database with foreign keys enabled on this connection."""
    path = _resolve_db_path(db_path)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def _backup_catalog_before_migration(path: Path, version: int) -> Optional[Path]:
    """Take a consistent SQLite backup before an additive catalog migration."""
    if not path.is_file() or path.stat().st_size == 0:
        return None

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = path.with_name(
        "{}.before_migration_v{}_{}{}".format(path.stem, version, stamp, path.suffix)
    )
    source = sqlite3.connect(str(path), timeout=30)
    target = sqlite3.connect(str(backup_path), timeout=30)
    try:
        source.backup(target)
        target.commit()
    finally:
        target.close()
        source.close()
    return backup_path


def initialize_catalog_db(db_path: Optional[PathLike] = None) -> Path:
    """Apply immutable, checksum-verified catalog migrations in ascending order."""
    for version, _name, schema_path in MIGRATIONS:
        if not schema_path.is_file():
            raise FileNotFoundError("Catalog migration file not found: {}".format(schema_path))

    path = _resolve_db_path(db_path)
    connection = connect_catalog_db(path)
    try:
        for version, name, schema_path in MIGRATIONS:
            schema_text = schema_path.read_text(encoding="utf-8")
            checksum = hashlib.sha256(schema_text.encode("utf-8")).hexdigest()

            migration_table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalog_schema_migrations'"
            ).fetchone()

            applied = None
            if migration_table:
                applied = connection.execute(
                    "SELECT checksum FROM catalog_schema_migrations WHERE version=?",
                    (version,),
                ).fetchone()

            if applied:
                if applied["checksum"] != checksum:
                    raise RuntimeError(
                        "Catalog migration v{} has already been applied with a different checksum. "
                        "Do not edit an applied migration; add a new versioned migration.".format(version)
                    )
                continue

            if version > 1:
                _backup_catalog_before_migration(path, version)

            migration_record = (
                "\nINSERT INTO catalog_schema_migrations(version, name, checksum) "
                "VALUES ({}, '{}', '{}');\n".format(
                    version, name.replace("'", "''"), checksum
                )
            )
            try:
                connection.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + schema_text
                    + migration_record
                    + "COMMIT;\n"
                )
            except Exception:
                connection.rollback()
                raise

        return path
    finally:
        connection.close()
