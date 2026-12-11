-- Durable audio indexing queue and tag snapshots.
-- This migration touches only data/catalog.db; backups.db and tg_media stay unchanged.

CREATE TABLE IF NOT EXISTS catalog_index_jobs (
    media_id            INTEGER PRIMARY KEY,
    status              TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending','processing','completed','skipped','failed')),
    attempts            INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    lease_until         TEXT,
    last_error          TEXT,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    completed_at        TEXT
);

CREATE INDEX IF NOT EXISTS idx_catalog_index_jobs_queue
    ON catalog_index_jobs(status, next_attempt_at, media_id);

CREATE TABLE IF NOT EXISTS catalog_index_results (
    media_id            INTEGER PRIMARY KEY
                        REFERENCES catalog_index_jobs(media_id) ON DELETE CASCADE,
    metadata_json       TEXT NOT NULL,
    confidence          REAL NOT NULL DEFAULT 0
                        CHECK (confidence >= 0 AND confidence <= 1),
    artist_public_id    TEXT,
    release_public_id   TEXT,
    track_public_id     TEXT,
    entity_build_status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (entity_build_status IN ('pending','created','matched','track_only','needs_review','failed')),
    entity_build_error  TEXT,
    created_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_catalog_index_results_confidence
    ON catalog_index_results(confidence, media_id);
