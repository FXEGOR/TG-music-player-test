# FX Music Catalog — database foundation

## Status

This branch contains the v1 **catalog schema**, a separate initializer, the first admin-only catalogue API, the `catalog-admin.html` management screen, and a tracked source snapshot of the current test backend (`app.py`).

This is still not a live database deployment: merging a GitHub pull request does not change PythonAnywhere automatically. The tracked backend files must be synced to the test PythonAnywhere project and the web app reloaded. On startup, the backend initializes `data/catalog.db` separately from the existing user-backup database (`backups.db`).

## Database boundary

Use a separate SQLite file named `catalog.db`.

- Keep the existing backup database and its `/api/save` and `/api/get` behaviour unchanged.
- Do not move current player data or Telegram media records into this database yet.
- Do not make the catalog a dependency of audio playback until the API and migration are implemented and tested.
- Enable SQLite foreign-key enforcement on every connection.

## What a catalog track means

A row in `tracks` represents a catalogued track/recording identity, not an audio file.

One catalog track can have:
- multiple artist credits with explicit roles;
- appearances on multiple releases;
- multiple genres, with at most one primary genre;
- multiple audio sources, including Telegram;
- multiple artwork choices;
- related versions such as remixes, live versions, acoustic versions or remasters.

Audio availability and rights are separate from the existence of the catalog entry. An entry can exist without an available audio source.

## Main table groups

| Area | Tables | Purpose |
|---|---|---|
| Artists | `artists`, `artist_aliases`, `artist_relations` | Artist identities, aliases, projects and group relationships |
| Releases | `releases`, `release_artists`, `release_tracks` | Albums, EPs, singles, compilations and track listings |
| Tracks | `tracks`, `track_artists`, `track_relations` | Track identity, credited roles and alternate versions |
| Genres | `genres`, `track_genres` | Hierarchical genres and subgenres |
| Audio | `audio_sources` | Telegram and future audio-provider/file references |
| Artwork | `artwork_assets`, `release_artworks`, `artist_images`, `track_artworks` | Cover images, artist images and manual selections |
| External references | `artist_external_ids`, `release_external_ids`, `track_external_ids` | MusicBrainz, Discogs, Spotify, Deezer and other IDs |
| Quality and history | `metadata_provenance`, `metadata_edits`, `catalog_notes` | Source confidence, manual overrides, change history and research notes |
| Public links | `entity_slugs` | Editable readable slugs while stable public IDs remain unchanged |
| Import | `catalog_import_batches`, `catalog_import_rows` | Staging and review of future XLSX/library imports |

## Identity and matching rules

1. The integer `id` is the internal relational key. The server must also assign an immutable random `public_id` (UUID) when creating an artist, release, track, audio source or artwork asset. Public URLs should resolve by `public_id`, not by a name.
2. Slugs are presentation aliases. When a slug changes, retain the previous row with `is_current = 0`; old links can redirect to the entity's current slug.
3. Never merge artists merely because their names match. External IDs and release/credit context are evidence, not an excuse for an unreviewed merge.
4. An external match starts as `suggested`. Mark it `confirmed` only after review.
5. Unknown metadata stays unknown. Do not invent a genre, artist identity, release date or cover.
6. A manual correction must be recorded in `metadata_edits` and represented as a manual override in `metadata_provenance`. Automated refreshes must not overwrite fields marked as manually overridden.
7. Genre hierarchy belongs in `genres.parent_id`. Remix/live/acoustic/remaster are version types or track relationships, not genres.

## Artwork rules

Artwork assets are separate from releases/tracks/artists. A release usually owns the primary album cover; track artwork is only needed when a specific track has a genuinely different image.

- Use `release_artworks.manually_set = 1` for a curator-selected cover.
- Keep the original `source_url` and attribution/provenance where known.
- `stored_key` is for an FX-controlled copy only when storing that image is permitted.
- A broken external image URL must not delete the artwork record or the release itself.
- Artist images and track-specific images use their corresponding mapping tables.

## Importing the attached research spreadsheet

The workbook should be treated as a **staging source**, not imported blindly as production truth.

- Artist and album names become candidate entities.
- Track rows become candidate tracks and release-track placements.
- The plus sign in the workbook's "Треки который есть у меня" column is a personal-ownership/availability note; it is not a global catalog property. It should be kept in the import row for review and mapped to a personal library only when that layer is implemented.
- Long descriptions and special notes should be preserved in `catalog_notes`.
- Remixer names are artist credits with the `remixer` role when the relationship is confirmed.
- Ambiguous versions and identities remain `needs_review` rather than being auto-merged.

## Local verification

Run the initializer tests from the repository root with `python -m unittest discover -s tests`. The helper records the applied schema version and checksum; do not edit the v1 SQL after it has been applied to a real database. Schema changes after deployment must use a new numbered migration.
## v1 does not implement yet

- Automatic matching/import from external catalogs.

The first admin API and panel are now implemented in `backend/catalog_admin.py` and `catalog-admin.html`. The panel currently supports track search/editing, basic artist and genre creation, manual track artwork, and review status. Server setup and allow-list configuration are documented in `backend/CATALOG_ADMIN_SETUP.md`.
- User accounts, personal library links, public playlists, comments or community features.

Those belong in later migrations and backend work. This branch includes a standalone initializer in `backend/catalog_db.py`; it creates `data/catalog.db` (or uses `FX_CATALOG_DB_PATH`) and refuses to open a file named `backups.db`. It is not called by the live app yet. Before deployment, place the current backend source under version control (without `private_config.py`, bot tokens or other secrets), review its database paths, then integrate the initializer deliberately.
