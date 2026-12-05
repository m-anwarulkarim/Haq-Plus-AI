"""Customer-safe tracking links: only absolute http(s) URLs ever reach a customer."""

from urllib.parse import urlsplit

MAX_TRACKING_URL = 1000


def safe_tracking_url(value: str | None) -> str | None:
    if not value or len(value) > MAX_TRACKING_URL:
        return None
    if any(char.isspace() or not char.isprintable() for char in value):
        return None
    try:
        parts = urlsplit(value)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme.lower() not in {"http", "https"} or not host:
        return None
    return value
