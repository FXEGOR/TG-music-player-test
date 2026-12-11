-- Additive indexing queue for audio-tag metadata.
-- Personal audio sources stay in the legacy media database; this queue stores
-- only a media row reference and never stores Telegram file IDs or audio bytes.
ALTER TABLE artists ADD COLUMN metadata_origin TEXT NOT NULL DEFAULT 'manual'
    CHECK (metadata_origin IN ('manual','audio_tags','external_provider'));
ALTER TABLE releases ADD COLUMN metadata_origin TEXT NOT NULL DEFAULT 'manual'
    CHECK (metadata_origin IN ('manual','audio_tags','external_provider'));
ALTER TABLE tracks ADD COLUMN metadata_origin TEXT NOT NULL DEFAULT 'manual'
    CHECK (metadata_origin IN ('manual','audio_tags','external_provider'));

CREATE INDEX IF NOT EXISTS idx_artists_metadata_origin
    ON artists(metadata_origin, visibility_status);
CREATE INDEX IF NOT EXISTS idx_releases_metadata_origin
    ON releases(metadata_origin, visibility_status);
CREATE INDEX IF NOT EXISTS idx_tracks_metadata_origin
    ON tracks(metadata_origin, visibility_status);

CREATE TABLE IF NOT EXISTS catalog_index_jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    media_id        INTEGER NOT NULL UNIQUE,
    owner_user_id   TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','processing','done','skipped','failed')),
    attempts        INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    lease_until     TEXT,
    last_error      TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_catalog_index_jobs_due
    ON catalog_index_jobs(status, next_attempt_at, id);
CREATE INDEX IF NOT EXISTS idx_catalog_index_jobs_lease
    ON catalog_index_jobs(status, lease_until);
