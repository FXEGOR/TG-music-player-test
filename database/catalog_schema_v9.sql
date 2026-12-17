-- Curator-selected video links for the FX recommends feed.
-- YouTube metadata remains in the existing short-lived public API cache.
CREATE TABLE IF NOT EXISTS youtube_recommended_videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL UNIQUE
        CHECK (length(video_id) = 11),
    channel_id TEXT NOT NULL
        CHECK (length(channel_id) = 24 AND substr(channel_id, 1, 2) = 'UC'),
    curator_note TEXT NOT NULL DEFAULT '',
    display_order INTEGER NOT NULL DEFAULT 0,
    visibility_status TEXT NOT NULL DEFAULT 'public'
        CHECK (visibility_status IN ('public', 'hidden')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_youtube_recommended_videos_public_order
    ON youtube_recommended_videos(visibility_status, display_order, id);

CREATE INDEX IF NOT EXISTS idx_youtube_recommended_videos_channel
    ON youtube_recommended_videos(channel_id, visibility_status, display_order);
