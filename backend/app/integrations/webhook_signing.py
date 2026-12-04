"""HMAC signing of inbound webhook requests (the store signs, we verify)."""

import hashlib
import hmac

SIGNATURE_PREFIX = "sha256="
SIGNATURE_HEADER = "X-HaqPlus-Signature"
TIMESTAMP_HEADER = "X-HaqPlus-Timestamp"
EVENT_ID_HEADER = "X-HaqPlus-Event-Id"


def sign(secret: str, timestamp: str, body: bytes) -> str:
    """Header value for `X-HaqPlus-Signature`: sha256=<hex hmac of "<timestamp>.<raw body>">."""
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return SIGNATURE_PREFIX + digest


def verify(secret: str, timestamp: str, body: bytes, header_value: str) -> bool:
    return hmac.compare_digest(sign(secret, timestamp, body).encode(), header_value.strip().encode())
