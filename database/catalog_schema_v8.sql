-- Curated YouTube music-mix channels. Only editorial fields are stored here;
-- YouTube API metadata remains in the short-lived 15-minute public cache.
CREATE TABLE IF NOT EXISTS youtube_featured_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id TEXT NOT NULL UNIQUE
        CHECK (length(channel_id) = 24 AND substr(channel_id, 1, 2) = 'UC'),
    custom_title TEXT NOT NULL DEFAULT '',
    editorial_description TEXT NOT NULL DEFAULT '',
    display_order INTEGER NOT NULL DEFAULT 0,
    visibility_status TEXT NOT NULL DEFAULT 'public'
        CHECK (visibility_status IN ('public', 'hidden')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_youtube_featured_channels_public_order
    ON youtube_featured_channels(visibility_status, display_order, id);
