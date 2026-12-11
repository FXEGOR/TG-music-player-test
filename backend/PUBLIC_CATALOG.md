# Public FX Catalog search and publication

## What becomes public

A catalog card has two independent states:

- `verification_status` describes editorial review (`draft`, `needs_review`, `verified`, `rejected`).
- `visibility_status` describes whether the card may appear in the public catalog (`private`, `public`).

The additive catalog schema v2 migration adds `visibility_status` to tracks, artists and releases. Existing records receive `private` by default; no existing track is published automatically.

For tracks, publication is allowed only when `verification_status='verified'`. Moving a public track back to review or rejection automatically makes it private again. Catalog Admin exposes the visibility selector separately from editorial status.

## Public search API

`GET /api/catalog/search?q=<query>&limit=<1..60>`

The endpoint is read-only and does not require Telegram authentication. It returns only tracks with both:

- `visibility_status='public'`
- `verification_status='verified'`

Search matches track title, linked artist names and published release titles. Search is Unicode case-insensitive, including Cyrillic.

The response contains public catalog identifiers and selected metadata only. It never selects or returns Telegram file IDs, personal media owner IDs, stream URLs, private notes or audio-source rows.

Artwork URLs are returned only when the linked artwork asset is marked `licensed` or `public_domain`. Catalog Admin has a separate artwork-rights selector; it defaults to `unknown`, so unknown, personal or merely user-supplied artwork is not exposed by the public search endpoint.

## Important separation

Publishing a catalog card makes its metadata discoverable; it does not publish an audio file. Telegram sources linked with `rights_status='personal'` stay personal and owner/admin-bound. The public search endpoint does not expose a playable source.

A public card with no audio source can be saved to a user's Media list as metadata. The current client marks it as a catalog card without a playable source; tapping it explains that playback is not connected yet. If a user's own playable media item is already linked to the same public catalog ID, search keeps that personal source and uses the canonical catalog metadata for display.

## Deployment

- GitHub Pages publishes `index.html`, `app.js` and `catalog-admin.html`.
- PythonAnywhere requires the updated `app.py`, `backend/catalog_admin.py`, `backend/catalog_db.py` and the new `backend/catalog_public.py`.
- Copy `database/catalog_schema_v2.sql` to the matching repository-relative `database/` directory. The initializer applies migrations in order and verifies checksums.
- Before applying a schema migration above v1, the initializer creates a consistent SQLite backup next to the catalog DB, named `catalog.before_migration_v2_<timestamp>.db`.
- Keep the existing `data/catalog.db`, `backups.db`, `private_config.py` and the rest of `data/` in place. Do not upload databases or secrets to GitHub.
- Reload the PythonAnywhere web app after all code and migration files are in place.

## Tests

Run from the repository root:

```bash
python -m unittest discover -s tests -p 'test_catalog_public.py' -v
python -m unittest discover -s tests -p 'test_catalog_db_migrations.py' -v
```
