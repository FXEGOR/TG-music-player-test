-- Owner-scoped display-name overrides for personal Telegram audio.
-- The original audio bytes, embedded tags, and legacy backups.db rows are untouched.

CREATE TABLE IF NOT EXISTS personal_media_metadata_overrides (
    media_id         INTEGER PRIMARY KEY,
    owner_user_id    TEXT NOT NULL,
    title_override  TEXT,
    artist_override TEXT,
    updated_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (title_override IS NULL OR length(title_override) <= 300),
    CHECK (artist_override IS NULL OR length(artist_override) <= 200),
    CHECK (title_override IS NOT NULL OR artist_override IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_personal_media_override_owner
    ON personal_media_metadata_overrides(owner_user_id, media_id);
