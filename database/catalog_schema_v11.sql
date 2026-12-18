-- Durable queue for popular artist catalog imports.
-- Provider lookups run from the scheduled GitHub Actions worker, never in the browser request.
CREATE TABLE IF NOT EXISTS popular_artist_seed_queue (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    seed_key        TEXT NOT NULL UNIQUE,
    seed_order      INTEGER NOT NULL,
    artist_name     TEXT NOT NULL,
    source          TEXT,
    status          TEXT NOT NULL DEFAULT 'queued'
                    CHECK (status IN ('queued','processing','completed','skipped','retry','failed')),
    attempts        INTEGER NOT NULL DEFAULT 0,
    last_error      TEXT,
    result_json     TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    completed_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_popular_artist_seed_queue_status
    ON popular_artist_seed_queue(status, seed_order, id);
