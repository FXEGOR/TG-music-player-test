# Catalog indexer worker setup

This workflow runs two independent background stages. Stage 1 reads tags from at most two personal Telegram audio files; stage 2 enriches at most two completed tag snapshots using Apple/iTunes and MusicBrainz. Both stages run outside the Telegram upload request, and the workflow response exposes aggregate counters only.

## One-time secret setup

1. In a PythonAnywhere Bash console, generate a dedicated token:

   `python3.13 -c "import secrets; print(secrets.token_urlsafe(48))"`

2. Copy the generated value directly into `private_config.py`:

   `FX_INDEXER_WORKER_TOKEN = "PASTE_THE_GENERATED_VALUE_HERE"`

3. In GitHub, open **Settings → Secrets and variables → Actions → New repository secret**.
4. Create a secret named `FX_INDEXER_WORKER_TOKEN` and paste the same value.
5. Reload the PythonAnywhere web app so the WSGI process imports the new setting.
6. After this workflow is merged into `main`, open **Actions → Catalog audio indexer worker** and run it once with **Run workflow**. Confirm that the request succeeds. The scheduled runs then continue automatically.

Do not commit `private_config.py`, paste the token into chat, or put it in workflow YAML.

## Operation

- The scheduled workflow runs every 10 minutes (UTC).
- Each run processes up to two audio-tag jobs, then up to two provider-enrichment jobs.
- Provider responses are cached; provider calls use shared per-provider rate-limit slots and retry/backoff.
- The provider stage does not download the personal audio again.
- The original Telegram audio remains personal. Provider matches create or enrich private catalog candidates; they do not automatically publish a track or album.
- A concurrency group prevents overlapping worker runs.
- The worker endpoint requires the dedicated Bearer token and returns aggregate counters only.
- Failed transient jobs use the queue's existing retry/backoff rules.
- The schedule is best-effort; GitHub may delay scheduled events during high load. The manual workflow dispatch remains available for diagnostics.
