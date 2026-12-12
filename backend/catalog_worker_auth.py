"""Authentication helpers for the external catalog indexer worker."""
from __future__ import annotations

import hmac


def worker_token_is_valid(authorization_header: str, expected_token: str) -> bool:
    """Validate a Bearer token without exposing expected credentials."""
    expected = str(expected_token or "").strip()
    if not expected:
        return False

    parts = str(authorization_header or "").strip().split(None, 1)
    if len(parts) != 2 or parts[0].casefold() != "bearer":
        return False

    provided = parts[1].strip()
    if not provided:
        return False

    try:
        return hmac.compare_digest(
            provided.encode("utf-8"),
            expected.encode("utf-8"),
        )
    except (TypeError, UnicodeError):
        return False
