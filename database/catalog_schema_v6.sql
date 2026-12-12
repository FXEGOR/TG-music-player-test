-- Durable cursor for automatically queuing older personal Telegram audio.
-- This table contains only progress counters; source rows and audio bytes stay in backups.db.

CREATE TABLE IF NOT EXISTS catalog_indexer_backfill_state (
    id              INTEGER PRIMARY KEY CHECK (id = 1),
    last_media_id   INTEGER NOT NULL DEFAULT 0 CHECK (last_media_id >= 0),
    scanned_count   INTEGER NOT NULL DEFAULT 0 CHECK (scanned_count >= 0),
    is_complete     INTEGER NOT NULL DEFAULT 0 CHECK (is_complete IN (0,1)),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

INSERT OR IGNORE INTO catalog_indexer_backfill_state
    (id, last_media_id, scanned_count, is_complete)
VALUES (1, 0, 0, 0);
