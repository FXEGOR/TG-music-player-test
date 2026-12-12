-- Provider-sourced artist genres; kept separate from track genres.
-- Artist cards are promoted only after cross-provider identity confirmation.
CREATE TABLE IF NOT EXISTS artist_genres (
    artist_id       INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    genre_id        INTEGER NOT NULL REFERENCES genres(id) ON DELETE RESTRICT,
    is_primary      INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0,1)),
    confidence      REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    source_note     TEXT,
    PRIMARY KEY (artist_id, genre_id)
);

CREATE INDEX IF NOT EXISTS idx_artist_genres_genre
    ON artist_genres(genre_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_artist_primary_genre
    ON artist_genres(artist_id) WHERE is_primary = 1;
