#!/usr/bin/env python3
"""GitHub-hosted Telegram audio indexer for PythonAnywhere's free tier.

Telegram files are downloaded on the GitHub runner, not through the
PythonAnywhere outbound proxy. Audio bytes are uploaded directly to a
token-protected, owner-aware processing endpoint; no files are published as
workflow artifacts and no Telegram identifiers or tags are written to logs.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, Optional

import requests


APP_BASE_URL = os.environ.get(
    "FX_APP_BASE_URL", "https://cute1world.pythonanywhere.com"
).rstrip("/")
MAX_AUDIO_BYTES = 20 * 1024 * 1024
CHUNK_SIZE = 64 * 1024


class WorkerError(RuntimeError):
    def __init__(self, code: str, *, fatal: bool = False):
        super().__init__(code)
        self.code = code
        self.fatal = fatal


def read_limited_response(response, *, max_bytes: int = MAX_AUDIO_BYTES) -> bytes:
    """Read a streamed Telegram response without exceeding the Bot API limit."""
    content_length = response.headers.get("Content-Length")
    if content_length:
        try:
            if int(content_length) > max_bytes:
                raise WorkerError("TELEGRAM_FILE_TOO_LARGE")
        except ValueError:
            pass

    chunks = bytearray()
    for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
        if not chunk:
            continue
        chunks.extend(chunk)
        if len(chunks) > max_bytes:
            raise WorkerError("TELEGRAM_FILE_TOO_LARGE")
    if not chunks:
        raise WorkerError("TELEGRAM_DOWNLOAD_FAILED")
    return bytes(chunks)


def _internal_post(
    session: requests.Session,
    path: str,
    worker_token: str,
    *,
    json_body: Optional[Dict[str, Any]] = None,
    data: Optional[Dict[str, Any]] = None,
    files=None,
    timeout=(15, 120),
) -> Dict[str, Any]:
    url = f"{APP_BASE_URL}{path}"
    try:
        response = session.post(
            url,
            headers={"Authorization": f"Bearer {worker_token}"},
            json=json_body,
            data=data,
            files=files,
            timeout=timeout,
        )
    except requests.RequestException:
        raise WorkerError("APP_UNAVAILABLE", fatal=True) from None

    try:
        if response.status_code < 200 or response.status_code >= 300:
            raise WorkerError(f"APP_HTTP_{response.status_code}", fatal=True)
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            raise WorkerError("APP_BAD_RESPONSE", fatal=True)
        return payload
    except (ValueError, TypeError):
        raise WorkerError("APP_BAD_RESPONSE", fatal=True) from None
    finally:
        response.close()


def _validate_bot_token(session: requests.Session, bot_token: str) -> None:
    """Check bot credentials before claiming any personal media jobs."""
    url = f"https://api.telegram.org/bot{bot_token}/getMe"
    try:
        response = session.get(url, timeout=(10, 20))
    except requests.RequestException:
        raise WorkerError("TELEGRAM_API_UNAVAILABLE", fatal=True) from None

    try:
        if response.status_code == 404:
            raise WorkerError("TELEGRAM_BOT_TOKEN_REJECTED", fatal=True)
        if response.status_code != 200:
            raise WorkerError(
                f"TELEGRAM_GETME_HTTP_{response.status_code}", fatal=True
            )
        payload = response.json()
        if not isinstance(payload, dict) or not payload.get("ok"):
            raise WorkerError("TELEGRAM_BOT_TOKEN_REJECTED", fatal=True)
        result = payload.get("result")
        if not isinstance(result, dict) or not result.get("is_bot"):
            raise WorkerError("TELEGRAM_BOT_TOKEN_REJECTED", fatal=True)
    except (ValueError, TypeError):
        raise WorkerError("TELEGRAM_BOT_TOKEN_REJECTED", fatal=True) from None
    finally:
        response.close()


def _telegram_file_info(
    session: requests.Session, bot_token: str, file_id: str
) -> Dict[str, Any]:
    url = f"https://api.telegram.org/bot{bot_token}/getFile"
    try:
        response = session.get(
            url,
            params={"file_id": file_id},
            timeout=(10, 25),
        )
    except requests.RequestException:
        raise WorkerError("TELEGRAM_GETFILE_FAILED") from None

    try:
        if response.status_code != 200:
            raise WorkerError(f"TELEGRAM_GETFILE_HTTP_{response.status_code}")
        payload = response.json()
        if not isinstance(payload, dict) or not payload.get("ok"):
            raise WorkerError("TELEGRAM_GETFILE_API_REJECTED")
        result = payload.get("result")
        if not isinstance(result, dict) or not result.get("file_path"):
            raise WorkerError("TELEGRAM_GETFILE_FAILED")
        return result
    except (ValueError, TypeError):
        raise WorkerError("TELEGRAM_GETFILE_FAILED") from None
    finally:
        response.close()


def _download_telegram_file(
    session: requests.Session, bot_token: str, file_path: str
) -> bytes:
    url = f"https://api.telegram.org/file/bot{bot_token}/{file_path}"
    try:
        response = session.get(url, stream=True, timeout=(15, 90))
    except requests.RequestException:
        raise WorkerError("TELEGRAM_DOWNLOAD_FAILED") from None

    try:
        if response.status_code != 200:
            raise WorkerError(f"TELEGRAM_DOWNLOAD_HTTP_{response.status_code}")
        return read_limited_response(response)
    except WorkerError:
        raise
    except requests.RequestException:
        raise WorkerError("TELEGRAM_DOWNLOAD_FAILED") from None
    finally:
        response.close()


def _report_failure(
    session: requests.Session,
    worker_token: str,
    media_id: int,
    reason: str,
) -> None:
    _internal_post(
        session,
        "/api/internal/catalog/indexer/fail",
        worker_token,
        json_body={"media_id": int(media_id), "reason": reason},
        timeout=(15, 30),
    )


def process_batch(limit: int = 2) -> Dict[str, int]:
    bot_token = os.environ.get("BOT_TOKEN", "").strip()
    worker_token = os.environ.get("FX_INDEXER_WORKER_TOKEN", "").strip()
    if not bot_token:
        raise WorkerError("MISSING_BOT_TOKEN", fatal=True)
    if not worker_token:
        raise WorkerError("MISSING_FX_INDEXER_WORKER_TOKEN", fatal=True)

    summary = {"claimed": 0, "completed": 0, "skipped": 0, "failed": 0, "failure_reasons": {}}
    with requests.Session() as session:
        _validate_bot_token(session, bot_token)
        for _ in range(max(1, min(int(limit), 2))):
            claim = _internal_post(
                session,
                "/api/internal/catalog/indexer/claim",
                worker_token,
                json_body={"limit": 1},
                timeout=(15, 45),
            )
            job = claim.get("job")
            if not isinstance(job, dict):
                break

            summary["claimed"] += 1
            media_id = int(job.get("media_id") or 0)
            file_id = str(job.get("file_id") or "").strip()
            if media_id <= 0 or not file_id:
                summary["failed"] += 1
                if media_id > 0:
                    _report_failure(
                        session, worker_token, media_id, "TELEGRAM_GETFILE_FAILED"
                    )
                continue

            try:
                file_info = _telegram_file_info(session, bot_token, file_id)
                reported_size = file_info.get("file_size")
                try:
                    if reported_size is not None and int(reported_size) > MAX_AUDIO_BYTES:
                        raise WorkerError("TELEGRAM_FILE_TOO_LARGE")
                except (TypeError, ValueError):
                    pass

                audio_bytes = _download_telegram_file(
                    session, bot_token, str(file_info["file_path"])
                )
                result = _internal_post(
                    session,
                    "/api/internal/catalog/indexer/complete",
                    worker_token,
                    data={"media_id": str(media_id)},
                    files={
                        "audio": (
                            "audio.bin",
                            audio_bytes,
                            "application/octet-stream",
                        )
                    },
                    timeout=(15, 150),
                )
                state = str(result.get("result") or "")
                if state in {"completed", "already_completed"}:
                    summary["completed"] += 1
                elif state == "skipped":
                    summary["skipped"] += 1
                else:
                    summary["failed"] += 1
            except WorkerError as exc:
                summary["failed"] += 1
                reason = (
                    exc.code
                    if exc.code in {
                        "TELEGRAM_GETFILE_FAILED",
                        "TELEGRAM_GETFILE_API_REJECTED",
                        "TELEGRAM_DOWNLOAD_FAILED",
                        "FILE_EXCEEDS_20_MIB_LIMIT",
                        "TELEGRAM_FILE_TOO_LARGE",
                    }
                    or exc.code.startswith("TELEGRAM_GETFILE_HTTP_")
                    or exc.code.startswith("TELEGRAM_DOWNLOAD_HTTP_")
                    else "WORKER_TRANSFER_FAILED"
                )
                failure_key = (
                    "FILE_EXCEEDS_20_MIB_LIMIT"
                    if reason == "TELEGRAM_FILE_TOO_LARGE"
                    else reason
                )
                reasons = summary["failure_reasons"]
                reasons[failure_key] = int(reasons.get(failure_key) or 0) + 1
                queue_reason = (
                    "TELEGRAM_GETFILE_FAILED"
                    if reason.startswith("TELEGRAM_GETFILE_")
                    else "TELEGRAM_DOWNLOAD_FAILED"
                    if reason.startswith("TELEGRAM_DOWNLOAD_")
                    else "FILE_EXCEEDS_20_MIB_LIMIT"
                    if failure_key == "FILE_EXCEEDS_20_MIB_LIMIT"
                    else "WORKER_TRANSFER_FAILED"
                )
                _report_failure(session, worker_token, media_id, queue_reason)
                if exc.fatal:
                    raise

    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Download and index a small Telegram audio batch"
    )
    parser.add_argument("--limit", type=int, default=2)
    args = parser.parse_args(argv)
    try:
        summary = process_batch(args.limit)
    except WorkerError as exc:
        # Never include exception text or request URLs; they may contain secrets.
        print(json.dumps({"status": "error", "code": exc.code}))
        return 1
    print(json.dumps({"status": "ok", **summary}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
