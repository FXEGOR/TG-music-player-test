# Catalog indexer worker setup

This workflow runs two independent background stages. Before stage 1, the worker automatically discovers older Telegram audio rows and tops up the durable queue to a small target backlog. Stage 1 reads tags from at most two personal Telegram audio files; stage 2 enriches at most two completed tag snapshots using Apple/iTunes and MusicBrainz. Both stages run outside the Telegram upload request, and the workflow response exposes aggregate counters only.

## One-time secret setup

1. In a PythonAnywhere Bash console, generate a dedicated token:

   `python3.13 -c "import secrets; print(secrets.token_urlsafe(48))"`

2. Copy the generated value directly into `private_config.py`:

   `FX_INDEXER_WORKER_TOKEN = "PASTE_THE_GENERATED_VALUE_HERE"`

3. In GitHub, open **Settings → Secrets and variables → Actions → New repository secret**.
4. Create a secret named `FX_INDEXER_WORKER_TOKEN` and paste the same value.
5. Reload the PythonAnywhere web app so the WSGI process imports the new setting.
6. After the code is merged into `main` and deployed to PythonAnywhere, a relevant push starts the worker automatically; its five-minute schedule continues the work. **Run workflow** is optional and is only for diagnostics.

Do not commit `private_config.py`, paste the token into chat, or put it in workflow YAML.

## Operation

- The worker starts after relevant indexing code/schema pushes to `main` and then runs every 5 minutes (UTC).
- Each run keeps up to 20 existing audio jobs queued, processes up to two audio-tag jobs, then up to two provider-enrichment jobs.
- Existing `tg_audio` rows are discovered by a persistent cursor; no manual backfill button is required. New uploads continue to enqueue immediately.
- Provider responses are cached; provider calls use shared per-provider rate-limit slots and retry/backoff.
- The provider stage does not download the personal audio again.
- The original Telegram audio remains personal. Provider matches create or enrich private catalog candidates; they do not automatically publish a track or album.
- Confirmed Apple album artwork is attached to private personal-library entries with `not_cleared` rights status. Public catalog endpoints continue to hide it until rights are cleared; use it alongside the Apple Music store link as required by Apple's promotional-content terms.
- A concurrency group prevents overlapping worker runs.
- The worker endpoint requires the dedicated Bearer token and returns aggregate counters only.
- Failed transient jobs use the queue's existing retry/backoff rules.
- The schedule is best-effort; GitHub may delay scheduled events during high load. The manual workflow dispatch remains available for diagnostics.
