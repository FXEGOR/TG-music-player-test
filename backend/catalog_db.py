"""Safe initializer for the separate FX music catalog SQLite database."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path
from typing import Optional, Union

PathLike = Union[str, os.PathLike]

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = PROJECT_ROOT / "database" / "catalog_schema_v1.sql"
PUBLICATION_MIGRATION_PATH = PROJECT_ROOT / "database" / "catalog_schema_v2.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "catalog.db"
SCHEMA_VERSION = 2

MIGRATIONS = (
    (1, "catalog-core-v1", SCHEMA_PATH),
    (2, "catalog-public-visibility-v2", PUBLICATION_MIGRATION_PATH),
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
