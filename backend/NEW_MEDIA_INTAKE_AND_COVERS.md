# New Telegram media intake and embedded artwork

## Catalog intake queue

The Catalog Admin **Новые поступления** tab is an admin-only intake view across all tg_audio rows received by this bot, including private chats, groups and channels. It displays the recorded source (chat type/title and sender metadata when Telegram provides it) and the original owner ID. Personal library APIs remain scoped to the authenticated Telegram user; the global intake view does not merge users' personal libraries.

The queue excludes media IDs already imported from the legacy library (fx_legacy_tg_media) and rows already linked through FX Personal Media. It does not change backups.db media rows or upload/copy the audio. When the administrator confirms an action, it creates a catalog audio_sources row that references the existing Telegram file_id and stable media ID. The source remains marked personal and does not become a public audio source.

- **Привязать** attaches the incoming audio source to the selected catalog track.
- **Добавить как черновик** creates a new track (and a new artist only when the performer name is meaningful) with verification_status=needs_review.
- Similar title/artist matches are suggestions only. A separate draft can be created only after an explicit confirmation.
- The source is marked rights_status=personal; this does not publish the audio or grant redistribution rights.
- Import is idempotent by provider=FX Personal Media and external_source_id=fx-tg-media:<tg_media.id>.

## Telegram upload handling

The webhook records Telegram file_unique_id, filename, MIME type, duration, size, source chat, message ID and sender metadata when available. Telegram update retries are idempotent by source chat/message. Exact file duplicates are blocked only within the same owner's personal media library (file_unique_id first, file_id as fallback). Matching title/artist/duration/size is used as a conservative fallback; a title/artist/duration-only match is a warning, not a block, so different versions are not silently discarded.

Private-chat acknowledgements go to that user. For group uploads, the bot tries to notify the sender in a private chat and falls back to the source group only if Telegram refuses the private message; the bot cannot initiate a private conversation with a user who has never started it. Channel posts have no individual sender and are visible in the admin intake queue without a bot reply.

Only updates actually delivered to the bot are recorded. Telegram group privacy mode may prevent a bot from seeing ordinary group messages unless the message is directed to it or the bot has permission/configuration to receive them.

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
- Copy app.py and the backend modules `catalog_intake.py`, `catalog_media_search.py`, `media_artwork.py`, and `telegram_intake.py` to the corresponding PythonAnywhere project paths. Keep the existing `private_config.py`, `backups.db`, and `data/catalog.db` in place.
- Back up backups.db and the existing data/ folder before deployment. Do not upload database files or extracted cover images to GitHub.
- Reload the PythonAnywhere web app.

## Searching incoming Telegram audio from Media

The Media search can include bot-received audio for Catalog Admins, including items
that have not yet been imported into the canonical catalog. It also searches
canonical titles and artist names for incoming items already linked to a catalog
track. Results are admin-only and do not expose Telegram file IDs or owner IDs.

Opening an incoming result mints a short-lived, admin-bound stream URL when playback
starts. Adding it to a personal playlist stores the stable incoming media row ID,
not a temporary stream URL and not a copy of the Telegram audio. The Telegram source
remains personal; this action does not publish or relicense it.

## Tests

Run from the repository root:

    python -m unittest discover -s tests -p 'test_catalog_intake.py' -v
    python -m unittest discover -s tests -p 'test_media_artwork.py' -v
    python -m unittest discover -s tests -p 'test_telegram_intake.py' -v
    python -m unittest discover -s tests -p 'test_catalog_media_search.py' -v
