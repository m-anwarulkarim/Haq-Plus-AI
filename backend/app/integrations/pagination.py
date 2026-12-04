"""Reads every page of a store feed safely and reports whether the read was COMPLETE.

Only a complete read may be used to deactivate products that disappeared from the feed.
"""

import asyncio
import hashlib
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal, Self
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.integrations import client
from app.integrations.client import FetchedResponse
from app.integrations.errors import IntegrationError
from app.integrations.parsers import parse_payload
from app.integrations.path_types import FieldPath
from app.integrations.paths import get_path

HARD_MAX_PAGES = 1000
HARD_MAX_ITEMS = 100_000
DEFAULT_MAX_PAGES = 200
DEFAULT_DEADLINE_SECONDS = 300

QueryParam = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.\[\]-]{1,50}$")]
Fetcher = Callable[[str, dict[str, str]], Awaitable[FetchedResponse]]


class PaginationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["none", "page", "offset", "cursor", "next_url"] = "none"
    page_param: QueryParam = "page"
    size_param: QueryParam | None = None
    page_size: int = Field(default=100, ge=1, le=1000)
    start_page: int = Field(default=1, ge=0, le=1)
    offset_param: QueryParam = "offset"
    limit_param: QueryParam = "limit"
    cursor_param: QueryParam | None = None
    next_cursor_path: FieldPath | None = None
    next_url_path: FieldPath | None = None
    link_header: bool = False
    max_pages: int = Field(default=DEFAULT_MAX_PAGES, ge=1, le=HARD_MAX_PAGES)
    max_items: int = Field(default=HARD_MAX_ITEMS, ge=1, le=HARD_MAX_ITEMS)

    @model_validator(mode="after")
    def _require_type_specific_fields(self) -> Self:
        if self.type == "cursor" and not (self.cursor_param and self.next_cursor_path):
            raise ValueError("cursor pagination needs cursor_param and next_cursor_path")
        if self.type == "next_url" and not (self.next_url_path or self.link_header):
            raise ValueError("next_url pagination needs next_url_path or link_header=true")
        return self


@dataclass
class FeedRead:
    payloads: list[Any] = field(default_factory=list)
    complete: bool = True
    stop_reason: str | None = None  # why the read is incomplete
    error: str | None = None  # a page failed after the first one
    first_response: FetchedResponse | None = None

    @property
    def pages(self) -> int:
        return len(self.payloads)


def with_query(url: str, params: dict[str, Any]) -> str:
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k not in params]
    query.extend((k, str(v)) for k, v in params.items())
    return urlunsplit(parts._replace(query=urlencode(query)))


def _origin(url: str) -> tuple[str, str, int]:
    parts = urlsplit(url)
    default_port = 443 if parts.scheme == "https" else 80
    return parts.scheme, (parts.hostname or "").lower(), parts.port or default_port


_LINK_PATTERN = re.compile(r"<([^>]*)>((?:\s*;\s*[^;,]+)*)")
_REL_NEXT = re.compile(r"""rel\s*=\s*["']?(?:[^"'\s;]*\s)?next(?:\s[^"';]*)?["']?""", re.IGNORECASE)


def next_link_from_header(header: str | None) -> str | None:
    for target, params in _LINK_PATTERN.findall(header or ""):
        if _REL_NEXT.search(params):
            return target.strip() or None
    return None


@dataclass
class _Cursor:
    """Mutable position of one read; kept private to this module."""

    config: PaginationConfig
    base_url: str
    page: int = 0
    offset: int = 0
    cursor: str | None = None
    seen: set[str] = field(default_factory=set)

    def first_url(self) -> str:
        c = self.config
        extra: dict[str, Any] = {}
        if c.size_param and c.type in {"page", "cursor", "next_url"}:
            extra[c.size_param] = c.page_size
        if c.type == "page":
            self.page = c.start_page
            extra[c.page_param] = self.page
        elif c.type == "offset":
            extra.update({c.offset_param: 0, c.limit_param: c.page_size})
        return with_query(self.base_url, extra) if extra else self.base_url

    def next_url(self, current_url: str, response: FetchedResponse, payload: Any, items: int) -> str | None:
        """URL of the next page, None when this was the last one. Raises on unsafe/looping links."""
        c = self.config
        if c.type == "page":
            self.page += 1
            return with_query(current_url, {c.page_param: self.page})
        if c.type == "offset":
            self.offset += items
            return with_query(current_url, {c.offset_param: self.offset, c.limit_param: c.page_size})
        if c.type == "cursor":
            value = get_path(payload, c.next_cursor_path or "")
            if value in (None, "", False) or isinstance(value, dict | list):
                return None
            if str(value) == self.cursor:
                raise _Loop
            self.cursor = str(value)
            return with_query(current_url, {c.cursor_param or "cursor": self.cursor})
        if c.type == "next_url":
            link = get_path(payload, c.next_url_path) if c.next_url_path else None
            if not isinstance(link, str) or not link.strip():
                link = next_link_from_header(response.headers.get("link")) if c.link_header else None
            if not link:
                return None
            resolved = urljoin(current_url, link.strip())
            if _origin(resolved) != _origin(self.base_url) or urlsplit(resolved).username:
                raise IntegrationError("Pagination link points to a different host; refusing to follow it")
            if resolved == current_url:
                raise _Loop
            return resolved
        return None


class _Loop(Exception):  # noqa: N818 - internal control flow
    pass


def _fingerprint(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


async def fetch_pages(
    url: str,
    headers: dict[str, str],
    *,
    response_format: str,
    pagination: PaginationConfig | None,
    count_items: Callable[[Any], int],
    deadline_seconds: float = DEFAULT_DEADLINE_SECONDS,
    first_page_only: bool = False,
    fetcher: Fetcher | None = None,
) -> FeedRead:
    """Fetches pages until the feed ends or a cap/deadline/error stops it.

    The first page failing raises IntegrationError; a later failure returns what was read with
    `complete=False`.
    """
    config = pagination or PaginationConfig()
    fetch = fetcher or client.fetch_response
    cursor = _Cursor(config, url)
    read = FeedRead()
    started = time.monotonic()
    request_url: str | None = cursor.first_url()
    total_items = 0

    while request_url is not None:
        if read.payloads and time.monotonic() - started > deadline_seconds:
            read.complete, read.stop_reason = False, "deadline"
            break
        try:
            response = await fetch(request_url, headers)
            payload = await asyncio.to_thread(parse_payload, response.body, response_format, response.content_type)
        except IntegrationError as exc:
            if not read.payloads:
                raise
            read.complete, read.stop_reason, read.error = False, "page_error", str(exc)
            break
        if read.first_response is None:
            read.first_response = response

        fingerprint = _fingerprint(response.body)
        if fingerprint in cursor.seen:
            read.complete, read.stop_reason = False, "repeated_page"
            break
        cursor.seen.add(fingerprint)

        items = count_items(payload)
        read.payloads.append(payload)
        total_items += items
        if first_page_only or items == 0:
            break
        try:
            request_url = cursor.next_url(request_url, response, payload, items)
        except _Loop:
            read.complete, read.stop_reason = False, "repeated_page"
            break
        except IntegrationError as exc:
            read.complete, read.stop_reason, read.error = False, "unsafe_link", str(exc)
            break
        if request_url is None:
            break
        if read.pages >= config.max_pages:
            read.complete, read.stop_reason = False, "max_pages"
            break
        if total_items >= config.max_items:
            read.complete, read.stop_reason = False, "max_items"
            break
    return read
