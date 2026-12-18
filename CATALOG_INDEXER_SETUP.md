# Catalog indexer worker setup

This workflow runs two independent background stages. Before stage 1, the worker automatically discovers older Telegram audio rows and tops up the durable queue to a small target backlog. Stage 1 downloads at most two personal Telegram audio files directly from Telegram on a GitHub-hosted runner, then sends the audio bytes to a protected PythonAnywhere endpoint for tag extraction and private catalog persistence. Stage 2 enriches at most two completed tag snapshots using Apple/iTunes and MusicBrainz.

PythonAnywhere Free routes outbound requests through a restricted proxy, and Telegram connectivity is not guaranteed there. The stage-1 downloader therefore runs on GitHub Actions rather than inside the PythonAnywhere app. The original personal-media database remains on PythonAnywhere; GitHub Actions does not receive database access.

## One-time secret setup

1. In a PythonAnywhere Bash console, generate a dedicated worker token:

   `python3.13 -c "import secrets; print(secrets.token_urlsafe(48))"`

2. Copy the generated value directly into `private_config.py`:

   `FX_INDEXER_WORKER_TOKEN = "PASTE_THE_GENERATED_VALUE_HERE"`

3. In GitHub, open **Settings → Secrets and variables → Actions → New repository secret**.
4. Create a secret named `FX_INDEXER_WORKER_TOKEN` and paste the same value.
5. Create a second repository secret named `BOT_TOKEN`. Its value must be the same Telegram bot token already configured as `BOT_TOKEN` in PythonAnywhere `private_config.py`.
6. Reload the PythonAnywhere web app so the WSGI process imports the new setting.

Do not commit `private_config.py`, paste either secret into chat, or put credentials in workflow YAML. The GitHub worker reads both values only from Actions secrets and never prints them.

## Operation

- The worker starts after relevant indexing code/schema pushes to `main` and then runs every 5 minutes (UTC).
- Stage 1 runs on the GitHub-hosted runner. It claims a single media job at a time, downloads from Telegram directly, and uploads the bytes to the private PythonAnywhere endpoint over HTTPS.
- The upload endpoint verifies the dedicated Bearer token, checks the active queue lease and the 20 MiB limit, then performs tag extraction and private catalog writes on PythonAnywhere.
- Audio bytes are transferred in memory by the worker. They are not stored as workflow artifacts, committed to GitHub, or printed in logs. The worker logs aggregate counts only.
- Each run processes at most two audio-tag jobs, then at most two provider-enrichment jobs.
- Existing `tg_audio` rows are discovered by a persistent cursor; no manual backfill button is required. New uploads continue to enqueue immediately.
- Provider responses are cached; provider calls use shared per-provider rate-limit slots and retry/backoff.
- The provider stage does not download the personal audio again.
- The original Telegram audio remains personal. Provider matches create or enrich private catalog candidates; they do not automatically publish a track or album.
- Confirmed Apple album artwork is attached to private personal-library entries with `not_cleared` rights status. Public catalog endpoints continue to hide it until rights are cleared; use it alongside the Apple Music store link as required by Apple's promotional-content terms.
- A concurrency group prevents overlapping worker runs.
- The claim/upload/failure endpoints require the dedicated Bearer token. The claim endpoint returns only the media ID and Telegram file ID required by the worker, not owner identifiers or tags.
- Failed transient jobs use the queue's existing retry/backoff rules.
- The separate **Popular artist catalog queue** workflow uses the same `FX_INDEXER_WORKER_TOKEN` secret. It polls the durable catalog queue every 5 minutes and processes up to three artist profiles per run. No additional GitHub secret or PythonAnywhere scheduled task is required.
- The schedule is best-effort; GitHub may delay scheduled events during high load. The manual workflow dispatch remains available for diagnostics.
