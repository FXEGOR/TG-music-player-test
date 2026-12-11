-- Catalog publication visibility, independent from editorial verification.
-- Existing cards remain private until an administrator explicitly publishes them.
ALTER TABLE tracks ADD COLUMN visibility_status TEXT NOT NULL DEFAULT 'private'
    CHECK (visibility_status IN ('private','public'));
ALTER TABLE artists ADD COLUMN visibility_status TEXT NOT NULL DEFAULT 'private'
    CHECK (visibility_status IN ('private','public'));
ALTER TABLE releases ADD COLUMN visibility_status TEXT NOT NULL DEFAULT 'private'
    CHECK (visibility_status IN ('private','public'));

CREATE INDEX IF NOT EXISTS idx_tracks_visibility_status
    ON tracks(visibility_status, verification_status);
CREATE INDEX IF NOT EXISTS idx_artists_visibility_status
    ON artists(visibility_status, verification_status);
CREATE INDEX IF NOT EXISTS idx_releases_visibility_status
    ON releases(visibility_status, verification_status);
