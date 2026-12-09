# Personal Telegram media deletion

FX exposes an authenticated delete operation for one exact row in a user's personal Telegram media library.

## API

`DELETE /api/tg_media/{telegram_user_id}/{media_row_id}`

The request must include the same verified Telegram WebApp init data as the existing media-list request. The URL user ID is checked against the authenticated Telegram identity. The SQL deletion is additionally restricted to the authenticated user's legacy ID forms (`{id}` and `test_{id}`).

The row ID is used rather than title/artist matching. If a user has several copies of a song, deleting one entry removes only that exact media row. A row owned by another user cannot be deleted.

## Deployment

After merging the change, sync these files to the PythonAnywhere test project:

- `app.py`
- `backend/user_media.py`

Then reload the PythonAnywhere web app so Flask registers the DELETE route and imports the helper.

The static frontend is updated separately through GitHub Pages:

- `app.js`
- `index.html`

This operation deletes the selected item from the user's legacy `tg_media` library. It does not erase the old backup database, remove files owned by another Telegram account, or delete the separate FX Catalog track card/audio-source record created by the earlier catalog import.
