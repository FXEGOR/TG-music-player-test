# New Telegram media intake and embedded artwork

## Catalog intake queue

The Catalog Admin **Новые поступления** tab reads only tg_audio rows owned by the authenticated catalog administrator. It excludes media IDs already imported from the legacy library (fx_legacy_tg_media) and rows already linked through FX Personal Media.

The queue does not change backups.db media rows or upload/copy the audio. When the administrator confirms an action, it creates a catalog audio_sources row that references the existing Telegram file_id and the stable personal media ID.

- **Привязать** attaches the incoming audio source to the selected catalog track.
- **Добавить как черновик** creates a new track (and a new artist only when the performer name is meaningful) with verification_status=needs_review.
- Similar title/artist matches are suggestions only. A separate draft can be created only after an explicit confirmation.
- The source is marked rights_status=personal; this does not publish the audio or grant redistribution rights.
- Import is idempotent by provider=FX Personal Media and external_source_id=fx-tg-media:<tg_media.id>.

## Embedded cover extraction

The backend can extract a raster front cover from MP3/ID3, FLAC, MP4/M4A and Ogg/Vorbis/Opus metadata when the installed Mutagen version supports the container/tag format. It rejects SVG and non-image payloads and limits a picture to 8 MiB.

Extraction is lazy: it runs when the full player or the admin incoming-media queue asks to resolve a missing image. The audio file is downloaded from Telegram only for that operation, with a 20 MiB cap matching the current bot upload limit. The embedded image is saved separately as:

    data/media_covers/<tg_media.id>.<jpg|png|webp|gif|bmp>

The original tg_media.file_id, file_path, and audio bytes are not changed. The private artwork file is not placed in a public static folder. The existing owner-bound signed /api/media-cover/<media_id> route serves it after checking the signed Telegram owner token. Telegram thumbnail and external cover search remain fallbacks.

A new additive tg_media.cover_embedded_checked_at column records that an embedded-image extraction was attempted. The backend migration increments PRAGMA user_version and creates the normal SQLite backup before the migration.

## Install Mutagen on PythonAnywhere

Mutagen is optional. Without it, the application continues to work and keeps the existing Telegram-thumbnail and iTunes/Deezer/MusicBrainz cover lookup fallbacks; embedded-image extraction is simply skipped.

To enable embedded extraction, activate the same virtualenv used by the PythonAnywhere web app, then run:

    pip install mutagen

Reload the PythonAnywhere web app after installing the package and deploying the updated backend files.

## Deployment

- GitHub Pages publishes the updated catalog-admin.html automatically.
- Copy app.py, backend/catalog_intake.py, and backend/media_artwork.py to the corresponding PythonAnywhere project paths, keeping the existing private_config.py, backups.db, and data/catalog.db in place.
- Back up backups.db and the existing data/ folder before deployment. Do not upload database files or extracted cover images to GitHub.
- Reload the PythonAnywhere web app.

## Tests

Run from the repository root:

    python -m unittest discover -s tests -p 'test_catalog_intake.py' -v
    python -m unittest discover -s tests -p 'test_media_artwork.py' -v
