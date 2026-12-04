import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx

from app.core.config import get_settings
from app.integrations.errors import IntegrationError
from app.integrations.ssrf import UnsafeUrlError, resolve_public_address

__all__ = [
    "IntegrationError",
    "StoreRejectedError",
    "StoreUnavailableError",
    "FetchedResponse",
    "build_http_client",
    "fetch_bytes",
    "fetch_json",
    "fetch_response",
    "post_json",
]

MAX_RESPONSE_BYTES = 5_000_000
MAX_IMAGE_BYTES = 5_000_000
POST_ATTEMPTS = 3
TIMEOUT = httpx.Timeout(10.0)
REASON_KEYS = ("message", "error", "detail", "reason")
MAX_REASON_CHARS = 300
RETRYABLE_CLIENT_STATUSES = frozenset({408, 425, 429})
_TAGS = re.compile(r"<[^>]*>")


class StoreRejectedError(IntegrationError):
    """The store answered with a 4xx: retrying the same request will not help (permanent)."""

    kind = "permanent"

    def __init__(self, status_code: int, reason: str | None = None, body: Any = None) -> None:
        suffix = f": {reason}" if reason else ""
        super().__init__(f"Store rejected the order (HTTP {status_code}){suffix}")
        self.status_code = status_code
        self.reason = reason
        self.body = body


class StoreUnavailableError(IntegrationError):
    """Timeout, transport failure or 5xx: the same request may succeed later (retryable)."""

    kind = "retryable"


def sanitize_reason(value: Any) -> str | None:
    """A short plain-text reason from untrusted store JSON: text only, tags and control chars removed."""
    if not isinstance(value, str):
        return None
    printable = "".join(ch if ch.isprintable() else " " for ch in _TAGS.sub(" ", value))
    text = " ".join(printable.split())
    return text[:MAX_REASON_CHARS] or None


def rejection_reason(body: Any) -> str | None:
    if not isinstance(body, dict):
        return None
    return next((r for key in REASON_KEYS if (r := sanitize_reason(body.get(key)))), None)


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


@dataclass(frozen=True)
class _Target:
    """What to actually request: the URL pinned to a validated IP, with Host/SNI preserved."""

    url: str
    headers: dict[str, str]
    extensions: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FetchedResponse:
    status_code: int
    content_type: str
    headers: Mapping[str, str]
    body: bytes


def build_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False)


async def _prepare(url: str, headers: dict[str, str]) -> _Target:
    try:
        address = await resolve_public_address(
            url, allow_private=get_settings().allow_private_integration_urls
        )
    except UnsafeUrlError as exc:
        raise IntegrationError(str(exc)) from exc
    if address is None:
        return _Target(url, headers)

    parts = urlsplit(url)
    port = f":{parts.port}" if parts.port else ""
    pinned_host = f"[{address}]" if ":" in address else address
    return _Target(
        url=urlunsplit(parts._replace(netloc=f"{pinned_host}{port}")),
        headers={**headers, "Host": f"{parts.hostname}{port}"},
        extensions={"sni_hostname": parts.hostname} if parts.scheme == "https" else {},
    )


async def fetch_response(
    url: str, headers: dict[str, str], *, max_bytes: int = MAX_RESPONSE_BYTES
) -> FetchedResponse:
    """GET with the full SSRF protections: public IP only, DNS pinned, no redirects, size cap."""
    target = await _prepare(url, headers)
    try:
        async with (
            build_http_client() as http,
            http.stream("GET", target.url, headers=target.headers, extensions=target.extensions) as response,
        ):
            if response.status_code >= 400:
                raise IntegrationError(f"Store returned HTTP {response.status_code}")
            if 300 <= response.status_code < 400:
                raise IntegrationError(
                    f"Store redirected the request (HTTP {response.status_code}); use the final URL"
                )
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > max_bytes:
                    raise IntegrationError("Store response is too large")
            return FetchedResponse(
                status_code=response.status_code,
                content_type=response.headers.get("content-type", "").split(";")[0].strip().lower(),
                headers=dict(response.headers),
                body=bytes(body),
            )
    except httpx.HTTPError as exc:
        raise IntegrationError(f"Store request failed: {type(exc).__name__}") from exc


async def fetch_json(url: str, headers: dict[str, str]) -> Any:
    response = await fetch_response(url, headers)
    try:
        return json.loads(response.body)
    except ValueError as exc:
        raise IntegrationError("Store response is not valid JSON") from exc


async def fetch_bytes(
    url: str, headers: dict[str, str] | None = None, max_bytes: int = MAX_IMAGE_BYTES
) -> bytes:
    """Downloads an image from an untrusted URL: SSRF-checked, no redirects, size-capped."""
    target = await _prepare(url, headers or {})
    try:
        async with (
            build_http_client() as http,
            http.stream("GET", target.url, headers=target.headers, extensions=target.extensions) as response,
        ):
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
            if not content_type.startswith("image/"):
                raise IntegrationError("URL did not return an image")
            declared = response.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > max_bytes:
                raise IntegrationError("Image is too large")
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > max_bytes:
                    raise IntegrationError("Image is too large")
    except httpx.HTTPError as exc:
        raise IntegrationError(f"Image request failed: {type(exc).__name__}") from exc
    return bytes(body)


async def post_json(
    url: str, headers: dict[str, str], payload: dict[str, Any], idempotency_key: str
) -> Any:
    """POSTs JSON. Raises StoreRejectedError (4xx, permanent) or StoreUnavailableError (retryable)."""
    target = await _prepare(url, {**headers, "Idempotency-Key": idempotency_key})
    last_error = "unknown error"
    async with build_http_client() as http:
        for _ in range(POST_ATTEMPTS):
            try:
                response = await http.post(
                    target.url, headers=target.headers, json=payload, extensions=target.extensions
                )
            except httpx.TransportError as exc:
                last_error = type(exc).__name__
                continue
            code = response.status_code
            if code >= 500 or code in RETRYABLE_CLIENT_STATUSES:
                last_error = f"HTTP {code}"
                continue
            if code >= 400:
                body = _json_or_none(response)
                raise StoreRejectedError(code, rejection_reason(body), body)
            body = _json_or_none(response)
            return body if body is not None else {}
    raise StoreUnavailableError(f"Store order API unavailable ({last_error})")
