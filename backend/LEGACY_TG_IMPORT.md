# FX Catalog: safe import of the personal legacy Telegram library

This standalone importer reads the old \`backups.db\` and writes only to the separate \`data/catalog.db\`. It does not change \`app.py\`, the Telegram webhook, the old media library, or the channel/chat records.

## Exact selection and safety checks

- The operator enters their own positive Telegram user ID locally in the visible PythonAnywhere terminal prompt, then repeats it to confirm. The ID is shown only in that terminal session; never paste it into chat, GitHub, command-line arguments, or a log.
- The ID must already exist in \`user_identities\` with provider \`telegram\`.
- The selected ID must have exactly **1,054 total rows: 1,026 \`tg_audio\` and 28 \`tg_video\`**. If the count differs, the script stops without writing.
- Only \`tg_audio\` rows for that one ID are considered. Videos are excluded. Channel/group IDs (negative IDs) and all other users are excluded by the exact \`user_id\` filter.
- \`backups.db\` is opened with SQLite \`mode=ro\` and \`query_only=ON\`.
- Default execution is a read-only dry-run. A write requires both \`--apply\` and \`--confirm IMPORT-PERSONAL-FX-MEDIA\`.
- Before any write, the script makes an SQLite online backup of \`catalog.db\` in the same folder.
- Source rows are idempotent using \`provider='fx_legacy_tg_media'\` plus the original \`tg_media.id\`. Re-running does not create another source for a row already imported.
- Exact normalized title + primary artist matches reuse one track record and attach distinct audio sources. Placeholder artist values such as `Telegram` / `<unknown>` do not create fake artists; those files remain separate draft tracks until the artist is identified. Ambiguous matches, missing titles/file IDs, or conflicting Telegram file IDs stop the entire write and must be reviewed.
- Existing track/artist records are not overwritten. New tracks and artists are created as \`needs_review\`.
- The catalog stores the Telegram \`file_id\` reference needed for a future playback integration. It does not store the Telegram user ID, chat ID, or raw file path. Cover URLs are preserved only when they are HTTPS; image rights remain \`unknown\`.

The importer does **not** copy audio bytes into FX storage or make Telegram playback use the new catalog yet. It creates catalog metadata and private Telegram source references. Playback integration and the two separately identified GitHub tracks are later steps.

## Install on the PythonAnywhere test project

After this change is merged, create \`scripts/\` in \`/home/cute1world/fxsync-test/\` and upload:

- \`scripts/import_legacy_tg_media.py\`

Keep the existing \`backups.db\`, \`private_config.py\`, and \`data/catalog.db\` in place. Do not upload any database file to GitHub.

## Step 1 — preview only

In a PythonAnywhere Bash console:

\`\`\`bash
cd /home/cute1world/fxsync-test
python scripts/import_legacy_tg_media.py
\`\`\`

Enter the personal Telegram ID at the hidden prompt. It is not echoed. Do not send it to anyone. The script reports counts only and makes no changes. The selection guard should report 1,054 total / 1,026 audio / 28 video, with 28 videos excluded.

Review the preview before proceeding. If it reports \`needs_review\` greater than zero, do not attempt a write; resolve the ambiguity first.

## Step 2 — commit only after reviewing the preview

\`\`\`bash
cd /home/cute1world/fxsync-test
python scripts/import_legacy_tg_media.py --apply --confirm IMPORT-PERSONAL-FX-MEDIA
\`\`\`

Enter the same personal Telegram ID at the hidden prompt. The importer will back up \`data/catalog.db\`, write all planned catalog rows in one SQLite transaction, and print counts. If the transaction fails, it rolls back.

No PythonAnywhere web-app reload is required for this standalone script. Check Catalog Admin counts after a successful import. Keep the pre-import catalog backup until the result is verified.

## Tests

Run from the repository root:

\`\`\`bash
python -m unittest discover -s tests -v
\`\`\`
