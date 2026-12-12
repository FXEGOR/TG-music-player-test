# Catalog indexer worker setup

This workflow drains the catalog audio-indexing queue on a schedule. It processes at most two audio files per run and does not expose user IDs, Telegram file IDs, or audio metadata in the workflow response.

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
- Each run processes at most two queue jobs.
- A concurrency group prevents overlapping worker runs.
- The worker endpoint requires the dedicated Bearer token and returns aggregate counters only.
- Failed transient jobs use the queue's existing retry/backoff rules.
- The schedule is best-effort; GitHub may delay scheduled events during high load. The manual workflow dispatch remains available for diagnostics.
