"""Safe URL rewriting for Telegram file downloads through the Cloudflare gateway."""
from __future__ import annotations

from urllib.parse import quote, unquote, urlsplit


def route_telegram_file_request(
    url: str,
    headers=None,
    *,
    bot_token: str,
    gateway_url: str,
    gateway_secret: str,
):
    """Route Telegram Bot API file URLs through the configured gateway.

    URLs already targeting the gateway, and URLs for unrelated hosts, are left
    untouched. The bot token is removed from the outgoing URL before the request
    is sent to the gateway.
    """
    request_headers = dict(headers or {})
    parsed = urlsplit(str(url))
    expected_prefix = "/file/bot{}/".format(str(bot_token or ""))

    if (
        parsed.scheme.casefold() != "https"
        or (parsed.hostname or "").casefold() != "api.telegram.org"
        or not bot_token
        or not gateway_url
        or not gateway_secret
        or not parsed.path.startswith(expected_prefix)
        or parsed.query
        or parsed.fragment
    ):
        return str(url), request_headers

    encoded_file_path = parsed.path[len(expected_prefix):]
    try:
        file_path = unquote(encoded_file_path, errors="strict")
    except (UnicodeDecodeError, ValueError):
        return str(url), request_headers

    if not file_path:
        return str(url), request_headers

    request_headers["Authorization"] = "Bearer {}".format(gateway_secret)
    gateway_base = str(gateway_url).rstrip("/")
    gateway_file_path = quote(file_path, safe="/")
    return "{}/file/{}".format(gateway_base, gateway_file_path), request_headers
