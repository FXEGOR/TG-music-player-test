-- FX Music Catalog — SQLite schema v1
-- This database is intentionally separate from the existing user-backup database.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS catalog_schema_migrations (
    version         INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    checksum        TEXT NOT NULL,
    applied_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS artists (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id           TEXT NOT NULL UNIQUE,
    name                TEXT NOT NULL,
    sort_name           TEXT,
    artist_type         TEXT NOT NULL DEFAULT 'unknown'
                        CHECK (artist_type IN ('person','group','project','orchestra','other','unknown')),
    disambiguation      TEXT,
    description         TEXT,
    country_code        TEXT,
    begin_date          TEXT,
    end_date            TEXT,
    verification_status TEXT NOT NULL DEFAULT 'needs_review'
                        CHECK (verification_status IN ('draft','needs_review','verified','rejected')),
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_artists_name ON artists(name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_artists_status ON artists(verification_status);

CREATE TABLE IF NOT EXISTS artist_aliases (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    artist_id   INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    alias       TEXT NOT NULL,
    locale      TEXT,
    alias_type  TEXT NOT NULL DEFAULT 'stage_name'
                CHECK (alias_type IN ('stage_name','former_name','transliteration','short_name','other')),
    source_url  TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (artist_id, alias, alias_type)
);

CREATE INDEX IF NOT EXISTS idx_artist_aliases_alias ON artist_aliases(alias COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS artist_relations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    artist_id           INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    related_artist_id   INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    relation_type       TEXT NOT NULL
                        CHECK (relation_type IN ('member_of','member','side_project_of','alias_of','collaboration','related_project','other')),
    note                TEXT,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (artist_id <> related_artist_id),
    UNIQUE (artist_id, related_artist_id, relation_type)
);

CREATE INDEX IF NOT EXISTS idx_artist_relations_related ON artist_relations(related_artist_id);

CREATE TABLE IF NOT EXISTS releases (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id           TEXT NOT NULL UNIQUE,
    title               TEXT NOT NULL,
    release_type        TEXT NOT NULL DEFAULT 'other'
                        CHECK (release_type IN ('album','ep','single','compilation','mixtape','soundtrack','other')),
    release_date        TEXT,
    date_precision      TEXT NOT NULL DEFAULT 'unknown'
                        CHECK (date_precision IN ('year','month','day','unknown')),
    country_code        TEXT,
    label               TEXT,
    catalog_number      TEXT,
    disambiguation      TEXT,
    notes               TEXT,
    verification_status TEXT NOT NULL DEFAULT 'needs_review'
                        CHECK (verification_status IN ('draft','needs_review','verified','rejected')),
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_releases_title ON releases(title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_releases_date ON releases(release_date);

CREATE TABLE IF NOT EXISTS tracks (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id           TEXT NOT NULL UNIQUE,
    title               TEXT NOT NULL,
    version_label       TEXT,
    version_type        TEXT NOT NULL DEFAULT 'original'
                        CHECK (version_type IN ('original','remix','live','acoustic','remaster','edit','instrumental','demo','cover','mashup','extended','radio_edit','other')),
    duration_ms         INTEGER CHECK (duration_ms IS NULL OR duration_ms >= 0),
    isrc                TEXT,
    language            TEXT,
    explicit_content    INTEGER NOT NULL DEFAULT 0 CHECK (explicit_content IN (0,1)),
    disambiguation      TEXT,
    notes               TEXT,
    verification_status TEXT NOT NULL DEFAULT 'needs_review'
                        CHECK (verification_status IN ('draft','needs_review','verified','rejected')),
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_tracks_title ON tracks(title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_tracks_isrc ON tracks(isrc);
CREATE INDEX IF NOT EXISTS idx_tracks_status ON tracks(verification_status);

CREATE TABLE IF NOT EXISTS track_artists (
    track_id    INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    artist_id   INTEGER NOT NULL REFERENCES artists(id) ON DELETE RESTRICT,
    role        TEXT NOT NULL DEFAULT 'primary'
                CHECK (role IN ('primary','featured','remixer','producer','composer','lyricist','vocalist','performer','other')),
    position    INTEGER NOT NULL DEFAULT 0,
    role_label  TEXT,
    PRIMARY KEY (track_id, artist_id, role)
);

CREATE INDEX IF NOT EXISTS idx_track_artists_artist ON track_artists(artist_id);

CREATE TABLE IF NOT EXISTS release_artists (
    release_id  INTEGER NOT NULL REFERENCES releases(id) ON DELETE CASCADE,
    artist_id   INTEGER NOT NULL REFERENCES artists(id) ON DELETE RESTRICT,
    role        TEXT NOT NULL DEFAULT 'primary'
                CHECK (role IN ('primary','featured','compilation_artist','producer','other')),
    position    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (release_id, artist_id, role)
);

CREATE INDEX IF NOT EXISTS idx_release_artists_artist ON release_artists(artist_id);

CREATE TABLE IF NOT EXISTS release_tracks (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    release_id           INTEGER NOT NULL REFERENCES releases(id) ON DELETE CASCADE,
    track_id             INTEGER NOT NULL REFERENCES tracks(id) ON DELETE RESTRICT,
    disc_number           INTEGER NOT NULL DEFAULT 1 CHECK (disc_number > 0),
    track_number          INTEGER NOT NULL CHECK (track_number > 0),
    track_title_override TEXT,
    notes                 TEXT,
    UNIQUE (release_id, disc_number, track_number)
);

CREATE INDEX IF NOT EXISTS idx_release_tracks_track ON release_tracks(track_id);

CREATE TABLE IF NOT EXISTS track_relations (
    track_id            INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    related_track_id    INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    relation_type       TEXT NOT NULL
                        CHECK (relation_type IN ('remix_of','live_version_of','acoustic_version_of','remaster_of','alternate_version_of','cover_of','instrumental_version_of','other')),
    note                TEXT,
    PRIMARY KEY (track_id, related_track_id, relation_type),
    CHECK (track_id <> related_track_id)
);

CREATE TABLE IF NOT EXISTS genres (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    slug        TEXT NOT NULL UNIQUE,
    parent_id   INTEGER REFERENCES genres(id) ON DELETE RESTRICT,
    description TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (parent_id IS NULL OR parent_id <> id)
);

CREATE INDEX IF NOT EXISTS idx_genres_parent ON genres(parent_id);
CREATE INDEX IF NOT EXISTS idx_genres_name ON genres(name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS track_genres (
    track_id        INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    genre_id        INTEGER NOT NULL REFERENCES genres(id) ON DELETE RESTRICT,
    is_primary      INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0,1)),
    confidence      REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    source_note     TEXT,
    PRIMARY KEY (track_id, genre_id)
);

CREATE INDEX IF NOT EXISTS idx_track_genres_genre ON track_genres(genre_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_track_primary_genre
    ON track_genres(track_id) WHERE is_primary = 1;

CREATE TABLE IF NOT EXISTS audio_sources (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id               TEXT NOT NULL UNIQUE,
    track_id                INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    source_type             TEXT NOT NULL
                            CHECK (source_type IN ('telegram','local_file','licensed_provider','external_link','other')),
    provider                TEXT,
    external_source_id      TEXT,
    telegram_file_id        TEXT,
    telegram_file_unique_id TEXT,
    telegram_chat_id        TEXT,
    telegram_message_id     TEXT,
    storage_key             TEXT,
    source_url              TEXT,
    mime_type               TEXT,
    codec                   TEXT,
    file_size_bytes         INTEGER CHECK (file_size_bytes IS NULL OR file_size_bytes >= 0),
    bitrate_kbps            INTEGER CHECK (bitrate_kbps IS NULL OR bitrate_kbps >= 0),
    sample_rate_hz          INTEGER CHECK (sample_rate_hz IS NULL OR sample_rate_hz >= 0),
    duration_ms             INTEGER CHECK (duration_ms IS NULL OR duration_ms >= 0),
    availability_status     TEXT NOT NULL DEFAULT 'unknown'
                            CHECK (availability_status IN ('unknown','available','missing','unavailable','blocked')),
    rights_status           TEXT NOT NULL DEFAULT 'unknown'
                            CHECK (rights_status IN ('unknown','personal','licensed','public_domain','user_supplied','not_cleared')),
    rights_note             TEXT,
    last_checked_at         TEXT,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_audio_sources_track ON audio_sources(track_id);
CREATE INDEX IF NOT EXISTS idx_audio_sources_telegram_unique ON audio_sources(telegram_file_unique_id);
CREATE INDEX IF NOT EXISTS idx_audio_sources_external_id ON audio_sources(source_type, provider, external_source_id);

CREATE TABLE IF NOT EXISTS artwork_assets (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id           TEXT NOT NULL UNIQUE,
    source_url          TEXT,
    stored_key          TEXT,
    provider            TEXT,
    provider_asset_id   TEXT,
    mime_type           TEXT,
    width_px            INTEGER CHECK (width_px IS NULL OR width_px > 0),
    height_px           INTEGER CHECK (height_px IS NULL OR height_px > 0),
    rights_status       TEXT NOT NULL DEFAULT 'unknown'
                        CHECK (rights_status IN ('unknown','personal','licensed','public_domain','user_supplied','not_cleared')),
    attribution         TEXT,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS release_artworks (
    release_id      INTEGER NOT NULL REFERENCES releases(id) ON DELETE CASCADE,
    artwork_id      INTEGER NOT NULL REFERENCES artwork_assets(id) ON DELETE RESTRICT,
    is_primary      INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0,1)),
    manually_set    INTEGER NOT NULL DEFAULT 0 CHECK (manually_set IN (0,1)),
    position        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (release_id, artwork_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_release_primary_artwork
    ON release_artworks(release_id) WHERE is_primary = 1;

CREATE TABLE IF NOT EXISTS artist_images (
    artist_id       INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    artwork_id      INTEGER NOT NULL REFERENCES artwork_assets(id) ON DELETE RESTRICT,
    is_primary      INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0,1)),
    manually_set    INTEGER NOT NULL DEFAULT 0 CHECK (manually_set IN (0,1)),
    position        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (artist_id, artwork_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_artist_primary_image
    ON artist_images(artist_id) WHERE is_primary = 1;

CREATE TABLE IF NOT EXISTS track_artworks (
    track_id        INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    artwork_id      INTEGER NOT NULL REFERENCES artwork_assets(id) ON DELETE RESTRICT,
    is_primary      INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0,1)),
    manually_set    INTEGER NOT NULL DEFAULT 0 CHECK (manually_set IN (0,1)),
    position        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (track_id, artwork_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_track_primary_artwork
    ON track_artworks(track_id) WHERE is_primary = 1;

CREATE TABLE IF NOT EXISTS artist_external_ids (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    artist_id       INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    provider        TEXT NOT NULL,
    external_id     TEXT NOT NULL,
    external_url    TEXT,
    match_status    TEXT NOT NULL DEFAULT 'suggested'
                    CHECK (match_status IN ('suggested','confirmed','rejected')),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (provider, external_id)
);

CREATE TABLE IF NOT EXISTS release_external_ids (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    release_id      INTEGER NOT NULL REFERENCES releases(id) ON DELETE CASCADE,
    provider        TEXT NOT NULL,
    external_id     TEXT NOT NULL,
    external_url    TEXT,
    match_status    TEXT NOT NULL DEFAULT 'suggested'
                    CHECK (match_status IN ('suggested','confirmed','rejected')),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (provider, external_id)
);

CREATE TABLE IF NOT EXISTS track_external_ids (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id        INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
    provider        TEXT NOT NULL,
    external_id     TEXT NOT NULL,
    external_url    TEXT,
    match_status    TEXT NOT NULL DEFAULT 'suggested'
                    CHECK (match_status IN ('suggested','confirmed','rejected')),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (provider, external_id)
);

CREATE TABLE IF NOT EXISTS metadata_provenance (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type         TEXT NOT NULL CHECK (entity_type IN ('artist','release','track','genre')),
    entity_id           INTEGER NOT NULL,
    field_name          TEXT NOT NULL,
    source_type         TEXT NOT NULL CHECK (source_type IN ('manual','external_api','import','derived')),
    source_name         TEXT,
    source_url          TEXT,
    confidence          REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('unverified','suggested','confirmed','rejected')),
    is_manual_override  INTEGER NOT NULL DEFAULT 0 CHECK (is_manual_override IN (0,1)),
    checked_at          TEXT,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_metadata_provenance_entity
    ON metadata_provenance(entity_type, entity_id, field_name);

CREATE TABLE IF NOT EXISTS metadata_edits (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type     TEXT NOT NULL CHECK (entity_type IN ('artist','release','track','genre','artwork')),
    entity_id       INTEGER NOT NULL,
    field_name      TEXT NOT NULL,
    old_value       TEXT,
    new_value       TEXT,
    actor_type      TEXT NOT NULL DEFAULT 'system'
                    CHECK (actor_type IN ('system','catalog_admin','user')),
    actor_id        TEXT,
    reason          TEXT,
    changed_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_metadata_edits_entity
    ON metadata_edits(entity_type, entity_id, changed_at);

CREATE TABLE IF NOT EXISTS catalog_notes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type     TEXT NOT NULL CHECK (entity_type IN ('artist','release','track')),
    entity_id       INTEGER NOT NULL,
    note_type       TEXT NOT NULL DEFAULT 'research'
                    CHECK (note_type IN ('research','curator','internal','public')),
    content         TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_catalog_notes_entity
    ON catalog_notes(entity_type, entity_id);

CREATE TABLE IF NOT EXISTS entity_slugs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type     TEXT NOT NULL CHECK (entity_type IN ('artist','release','track')),
    entity_id       INTEGER NOT NULL,
    slug            TEXT NOT NULL,
    is_current      INTEGER NOT NULL DEFAULT 1 CHECK (is_current IN (0,1)),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (entity_type, slug)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_entity_current_slug
    ON entity_slugs(entity_type, entity_id) WHERE is_current = 1;

CREATE INDEX IF NOT EXISTS idx_entity_slugs_entity
    ON entity_slugs(entity_type, entity_id);

CREATE TABLE IF NOT EXISTS catalog_import_batches (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name     TEXT NOT NULL,
    source_file_name TEXT,
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','processing','completed','completed_with_errors','failed')),
    total_rows      INTEGER NOT NULL DEFAULT 0 CHECK (total_rows >= 0),
    imported_rows   INTEGER NOT NULL DEFAULT 0 CHECK (imported_rows >= 0),
    rejected_rows   INTEGER NOT NULL DEFAULT 0 CHECK (rejected_rows >= 0),
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    completed_at    TEXT
);

CREATE TABLE IF NOT EXISTS catalog_import_rows (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id            INTEGER NOT NULL REFERENCES catalog_import_batches(id) ON DELETE CASCADE,
    row_number          INTEGER NOT NULL,
    raw_row_json        TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending','matched','imported','needs_review','rejected','error')),
    target_entity_type  TEXT CHECK (target_entity_type IN ('artist','release','track')),
    target_entity_id    INTEGER,
    note                TEXT,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (batch_id, row_number)
);
