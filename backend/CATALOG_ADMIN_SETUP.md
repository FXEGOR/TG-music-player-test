# FX Catalog Admin — server setup

The first catalogue administration screen is served as `catalog-admin.html` from the same GitHub Pages app. Its API lives in `backend/catalog_admin.py` and reuses the existing Telegram WebApp validator from the PythonAnywhere app.

## Admin allow-list

Add one setting to the test server's existing `private_config.py` (do not commit that file):

```python
# Replace this with your own numeric Telegram account ID.
FX_CATALOG_ADMIN_IDS = "YOUR_TELEGRAM_NUMERIC_ID"
```

A comma-separated string or a Python list/tuple/set is also accepted. If the setting is absent or empty, nobody can use the catalogue editor. Do not put Telegram IDs or secrets into the public frontend.

## Database file

The server initializes a separate SQLite file at:

```
data/catalog.db
```

You can override this with `FX_CATALOG_DB_PATH` in the server environment or `private_config.py`. The catalog initializer refuses a file named `backups.db`. The existing `backups.db`, `/api/save`, `/api/get`, Telegram media and playback logic remain separate.

## Deploying the test backend

After merging the change, sync these repository files to the existing test project directory on PythonAnywhere:

- `app.py`
- `backend/catalog_admin.py`
- `backend/catalog_db.py`
- `backend/__init__.py`
- `database/catalog_schema_v1.sql`

Then add `FX_CATALOG_ADMIN_IDS` to the private config and reload the PythonAnywhere web app. On app import, the new catalog database and v1 schema are initialized. No manual SQL setup is required.

The Flask CORS allow-list in `app.py` includes `PUT` for track edits. Keep the existing allowed origin configuration for the GitHub Pages test frontend.

## Current panel scope

- View catalogue counts and search tracks by title, credited artist or genre.
- Create a draft track and edit its title, performers (multiple credits), version type/label, duration, genres/subgenres, status, notes and individual track artwork URL. Performer names can be entered directly in the track form: existing names are reused, and names not yet in the catalog are created as draft artist records and linked to the track in the same save.
- Create artist records and genre/subgenre records. Artist creation is also available inline from the track editor, without switching tabs.
- Manual metadata changes are logged in `metadata_edits`; applicable manual fields are marked in `metadata_provenance`.

This first screen does not yet include release/album editing, bulk import, artist merging, public entity cards, or account-level moderation. Those are later catalogue milestones.

Every admin API call validates Telegram `initData` through the existing backend auth decorator and then checks `FX_CATALOG_ADMIN_IDS`. Hiding the button in the frontend is only a convenience; the server-side allow-list is the actual access control.
