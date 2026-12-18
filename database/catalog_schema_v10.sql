-- Promote a small curated set of popular artists in the existing public catalog.
-- NULL means the artist is not part of the seeded featured directory.
ALTER TABLE artists ADD COLUMN featured_order INTEGER;

CREATE INDEX IF NOT EXISTS idx_artists_featured_order
    ON artists(visibility_status, verification_status, featured_order);
