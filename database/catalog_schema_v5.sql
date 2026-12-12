-- Second-stage provider enrichment queue, response cache, and shared rate-limit slots.
-- This migration only extends data/catalog.db. Personal audio and backups.db are untouched.

CREATE TABLE IF NOT EXISTS catalog_metadata_enrichment_jobs (
    media_id            INTEGER PRIMARY KEY
                        REFERENCES catalog_index_jobs(media_id) ON DELETE CASCADE,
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

CREATE INDEX IF NOT EXISTS idx_catalog_metadata_enrichment_queue
    ON catalog_metadata_enrichment_jobs(status, next_attempt_at, media_id);

CREATE TABLE IF NOT EXISTS catalog_provider_cache (
    provider        TEXT NOT NULL,
    cache_key       TEXT NOT NULL,
    response_json   TEXT NOT NULL,
    fetched_at      REAL NOT NULL,
    expires_at      REAL NOT NULL,
    PRIMARY KEY (provider, cache_key)
);

CREATE INDEX IF NOT EXISTS idx_catalog_provider_cache_expiry
    ON catalog_provider_cache(expires_at);

CREATE TABLE IF NOT EXISTS catalog_provider_request_state (
    provider        TEXT PRIMARY KEY,
    next_slot_at    REAL NOT NULL DEFAULT 0
);

-- Existing first-stage results must also enter the new enrichment queue.
-- This is metadata-only work; no Telegram audio is downloaded by this migration.
INSERT OR IGNORE INTO catalog_metadata_enrichment_jobs (media_id, status, attempts)
SELECT j.media_id, 'pending', 0
  FROM catalog_index_jobs j
  JOIN catalog_index_results r ON r.media_id = j.media_id
 WHERE j.status = 'completed';
