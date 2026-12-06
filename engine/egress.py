"""Authenticated local egress proxy configuration for media extractors."""

import os
import re

PROXY_HOST = "127.0.0.1"
PROXY_PORT = 18924
_TOKEN_PATTERN = re.compile(r"^[a-f0-9]{64}$")


def get_ytdlp_proxy_url(token: str | None = None) -> str:
    """Return the authenticated loopback proxy URL without logging its secret."""
    secret = (token if token is not None else os.environ.get("BRIDGE_AUTH_TOKEN", "")).strip()
    if not _TOKEN_PATTERN.fullmatch(secret):
        raise RuntimeError(
            "Authenticated media egress proxy is unavailable; direct yt-dlp networking is disabled."
        )
    return f"http://contentstudio:{secret}@{PROXY_HOST}:{PROXY_PORT}"


def redact_egress_secret(value: object, token: str | None = None) -> str:
    """Remove the bridge secret and proxy userinfo from diagnostics."""
    message = str(value)
    secret = (token if token is not None else os.environ.get("BRIDGE_AUTH_TOKEN", "")).strip()
    if _TOKEN_PATTERN.fullmatch(secret):
        message = message.replace(secret, "[REDACTED]")
        message = message.replace(
            f"http://contentstudio:[REDACTED]@{PROXY_HOST}:{PROXY_PORT}",
            f"http://{PROXY_HOST}:{PROXY_PORT}",
        )
    return message
