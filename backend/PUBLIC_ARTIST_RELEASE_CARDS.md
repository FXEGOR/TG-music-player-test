# FX Artist and Release Cards

## Public card APIs

The public APIs expose catalog metadata only; they never return audio sources, Telegram file IDs, personal owners, private notes or stream URLs.

- `GET /api/catalog/artists/<public_id>` returns a published and verified artist card.
- `GET /api/catalog/artists?limit=24&q=...` returns a searchable directory of recently updated, published and verified artist cards. The Home page shows this directory so each musician becomes discoverable as soon as their own profile is confirmed; other indexing jobs can continue.
- `GET /api/catalog/releases/<public_id>` returns a published and verified release card.

An entity must have both `visibility_status='public'` and `verification_status='verified'`. Non-public or unverified cards return 404.

### Artist card

The response includes the artist name/type, public description, country and dates, aliases, confirmed HTTPS external links, approved profile image, published releases and published tracks.

Artist tracks include the linked public artist/release IDs where available, so the client can navigate between cards.

### Release card

The response includes release type/date/label, confirmed HTTPS external links, approved artwork, visible artist credits and a track list ordered by disc and track number. Only published and verified tracks are included.

Artwork URLs appear only when the related asset has `rights_status='licensed'` or `rights_status='public_domain'`. Unknown, personal or unreviewed images are not exposed.

## Catalog Admin

The admin panel now supports:

- Editing an artist profile, verification and public visibility.
- Saving an artist image with an explicit rights status.
- Adding confirmed external profile IDs/links.
- Creating/editing releases, associating artists, adding catalog tracks and ordering the track list.
- Setting release verification and public visibility independently.

Publishing an artist/release requires its verification status to be `verified`. A card moved back to review/rejected is automatically hidden from public APIs.

## Client navigation

Artist/release links are opened within the existing Media subpage area. Navigation keeps an in-app history stack, so Back returns from a release to its artist and then to the original Media section.

The artist name in a track row/full player and the three-dot track actions navigate only when the track has a linked, public FX artist card. The release action behaves the same for a linked public release. No external VK search is used as a fallback.

A public card with no local playable source can be saved as metadata to a user's Media. If an actual playable source is already linked to the same catalog card, the Media action reuses that source rather than creating a second metadata-only row.

## Playback state restoration fix

When the Mini App returns to the foreground, the personal-media refresh can call `restoreLocalQueuePlayerUI`. That function now checks the active playback session and the live HTML audio/video element before changing the Play/Pause icons. A still-playing media element keeps the Pause icon and Media Session playing state instead of being overwritten by a stale paused UI state.

## Deployment

This change does not add a new database schema migration. It uses the catalog v2 schema already introduced by the public catalog PR.

- GitHub Pages: update `app.js`, `index.html`, and `catalog-admin.html`.
- PythonAnywhere: update `app.py` and `backend/catalog_admin.py`; add `backend/catalog_public_entities.py`.
- Preserve `data/catalog.db`, `backups.db`, `private_config.py` and all existing data. Do not copy the catalog database from GitHub.
- Reload the PythonAnywhere web app after all backend files are in place.

## Tests

```bash
python -m unittest discover -s tests -p 'test_catalog_public_entities.py' -v
```
