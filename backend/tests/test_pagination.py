import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.integrations.client import FetchedResponse
from app.integrations.errors import IntegrationError
from app.integrations.pagination import (
    PaginationConfig,
    fetch_pages,
    next_link_from_header,
    with_query,
)

BASE = "https://store.test/api/products"


def response(payload: Any, headers: dict[str, str] | None = None) -> FetchedResponse:
    return FetchedResponse(200, "application/json", headers or {}, json.dumps(payload).encode())


class FakeFeed:
    """Serves pages by the request URL and records every URL requested."""

    def __init__(self, handler: Any) -> None:
        self.handler = handler
        self.requested: list[str] = []

    async def __call__(self, url: str, headers: dict[str, str]) -> FetchedResponse:
        self.requested.append(url)
        result = self.handler(url)
        if isinstance(result, Exception):
            raise result
        return result


def count(payload: Any) -> int:
    return len(payload.get("items", []))


async def read(feed: FakeFeed, config: dict[str, Any] | None, **kwargs: Any):
    return await fetch_pages(
        BASE,
        {},
        response_format="json",
        pagination=PaginationConfig.model_validate(config) if config else None,
        count_items=count,
        fetcher=feed,
        **kwargs,
    )


def numbered(total: int, size: int, param: str = "page", start: int = 1):
    def handler(url: str) -> FetchedResponse:
        from urllib.parse import parse_qs, urlsplit

        query = parse_qs(urlsplit(url).query)
        page = int(query.get(param, [start])[0]) - start
        chunk = list(range(page * size, min(total, (page + 1) * size)))
        return response({"items": [{"id": i} for i in chunk]})

    return handler


async def test_no_pagination_reads_one_page_completely() -> None:
    feed = FakeFeed(lambda url: response({"items": [{"id": 1}]}))

    result = await read(feed, None)

    assert result.complete and result.pages == 1 and feed.requested == [BASE]


async def test_page_pagination_reads_until_an_empty_page() -> None:
    feed = FakeFeed(numbered(5, 2))

    result = await read(feed, {"type": "page", "size_param": "per_page", "page_size": 2})

    assert result.complete and sum(count(p) for p in result.payloads) == 5
    assert feed.requested[0] == f"{BASE}?per_page=2&page=1"
    assert feed.requested[-1].endswith("page=4")


async def test_page_pagination_can_start_at_zero_and_keeps_existing_query() -> None:
    feed = FakeFeed(numbered(3, 2, start=0))
    feed_url = f"{BASE}?lang=bn"

    result = await fetch_pages(
        feed_url, {}, response_format="json", count_items=count, fetcher=feed,
        pagination=PaginationConfig(type="page", start_page=0, page_size=2),
    )  # fmt: skip

    assert result.complete and sum(count(p) for p in result.payloads) == 3
    assert feed.requested[0] == f"{BASE}?lang=bn&page=0"


async def test_offset_pagination_advances_by_items_received() -> None:
    def handler(url: str) -> FetchedResponse:
        from urllib.parse import parse_qs, urlsplit

        offset = int(parse_qs(urlsplit(url).query)["offset"][0])
        return response({"items": [{"id": i} for i in range(offset, min(offset + 2, 5))]})

    feed = FakeFeed(handler)

    result = await read(feed, {"type": "offset", "page_size": 3})

    assert result.complete and sum(count(p) for p in result.payloads) == 5
    assert "offset=0" in feed.requested[0] and "limit=3" in feed.requested[0]
    assert "offset=2" in feed.requested[1] and "offset=4" in feed.requested[2]


async def test_cursor_pagination_follows_the_cursor_until_it_is_empty() -> None:
    pages = {None: ("c1", [1, 2]), "c1": ("c2", [3]), "c2": (None, [4])}

    def handler(url: str) -> FetchedResponse:
        from urllib.parse import parse_qs, urlsplit

        cursor = parse_qs(urlsplit(url).query).get("after", [None])[0]
        nxt, ids = pages[cursor]
        return response({"items": [{"id": i} for i in ids], "meta": {"next": nxt}})

    feed = FakeFeed(handler)
    config = {"type": "cursor", "cursor_param": "after", "next_cursor_path": "meta.next"}

    result = await read(feed, config)

    assert result.complete and result.pages == 3
    assert feed.requested == [BASE, f"{BASE}?after=c1", f"{BASE}?after=c2"]


async def test_cursor_that_never_changes_is_a_loop_and_marks_the_read_incomplete() -> None:
    counter = iter(range(100))
    feed = FakeFeed(lambda url: response({"items": [{"id": next(counter)}], "meta": {"next": "same"}}))
    config = {"type": "cursor", "cursor_param": "after", "next_cursor_path": "meta.next"}

    result = await read(feed, config)

    assert not result.complete and result.stop_reason == "repeated_page" and result.pages == 2


async def test_next_url_follows_relative_and_absolute_links_on_the_same_host() -> None:
    pages = {
        BASE: {"items": [{"id": 1}], "next": "/api/products?page=2"},
        "https://store.test/api/products?page=2": {"items": [{"id": 2}], "next": "https://store.test/api/products?page=3"},
        "https://store.test/api/products?page=3": {"items": [{"id": 3}], "next": None},
    }
    feed = FakeFeed(lambda url: response(pages[url]))

    result = await read(feed, {"type": "next_url", "next_url_path": "next"})

    assert result.complete and result.pages == 3


@pytest.mark.parametrize(
    "link",
    [
        "https://evil.test/steal",
        "http://store.test/api/products?page=2",
        "https://store.test:8443/api/products?page=2",
        "https://user:pw@store.test/api/products",
        "https://store.test.evil.test/x",
    ],
)
async def test_next_url_never_leaves_the_configured_origin(link: str) -> None:
    feed = FakeFeed(lambda url: response({"items": [{"id": 1}], "next": link}))

    result = await read(feed, {"type": "next_url", "next_url_path": "next"})

    assert not result.complete and result.stop_reason == "unsafe_link"
    assert "different host" in (result.error or "")
    assert feed.requested == [BASE]  # the foreign URL was never requested


async def test_link_header_pagination() -> None:
    def handler(url: str) -> FetchedResponse:
        if url == BASE:
            return response({"items": [{"id": 1}]}, {"link": f'<{BASE}?page=2>; rel="next", <{BASE}?page=9>; rel="last"'})
        return response({"items": [{"id": 2}]})

    feed = FakeFeed(handler)

    result = await read(feed, {"type": "next_url", "link_header": True})

    assert result.complete and result.pages == 2 and feed.requested[1] == f"{BASE}?page=2"


def test_link_header_parser() -> None:
    assert next_link_from_header('<https://a.test/2>; rel="next"') == "https://a.test/2"
    assert next_link_from_header('<https://a.test/1>; rel="prev", <https://a.test/3>; rel=next') == "https://a.test/3"
    assert next_link_from_header('<https://a.test/1>; rel="prev"') is None
    assert next_link_from_header(None) is None


async def test_max_pages_stops_an_endless_feed_and_marks_it_incomplete() -> None:
    feed = FakeFeed(numbered(10_000, 2))

    result = await read(feed, {"type": "page", "page_size": 2, "max_pages": 3})

    assert not result.complete and result.stop_reason == "max_pages" and result.pages == 3


async def test_max_items_stops_the_read_and_marks_it_incomplete() -> None:
    feed = FakeFeed(numbered(10_000, 5))

    result = await read(feed, {"type": "page", "page_size": 5, "max_items": 10})

    assert not result.complete and result.stop_reason == "max_items" and result.pages == 2


async def test_a_feed_that_ends_exactly_at_the_cap_is_still_complete() -> None:
    feed = FakeFeed(numbered(4, 2))

    result = await read(feed, {"type": "page", "page_size": 2, "max_pages": 3})

    assert result.complete and result.pages == 3  # two data pages and the empty terminator


async def test_a_store_that_ignores_paging_params_is_detected_as_repeating() -> None:
    feed = FakeFeed(lambda url: response({"items": [{"id": 1}, {"id": 2}]}))

    result = await read(feed, {"type": "page", "page_size": 2})

    assert not result.complete and result.stop_reason == "repeated_page" and result.pages == 1


async def test_deadline_stops_the_read_between_pages() -> None:
    feed = FakeFeed(numbered(100, 2))

    result = await read(feed, {"type": "page", "page_size": 2}, deadline_seconds=-1)

    assert not result.complete and result.stop_reason == "deadline" and result.pages == 1


async def test_failure_on_a_later_page_returns_partial_data() -> None:
    def handler(url: str) -> FetchedResponse | IntegrationError:
        return numbered(10, 2)(url) if url.endswith("page=1") else IntegrationError("Store returned HTTP 503")

    result = await read(FakeFeed(handler), {"type": "page", "page_size": 2})

    assert not result.complete and result.stop_reason == "page_error"
    assert result.error == "Store returned HTTP 503" and result.pages == 1


async def test_failure_on_the_first_page_raises() -> None:
    feed = FakeFeed(lambda url: IntegrationError("Store returned HTTP 500"))

    with pytest.raises(IntegrationError, match="HTTP 500"):
        await read(feed, {"type": "page"})


async def test_first_page_only_never_requests_more() -> None:
    feed = FakeFeed(numbered(100, 2))

    result = await read(feed, {"type": "page", "page_size": 2}, first_page_only=True)

    assert result.pages == 1 and len(feed.requested) == 1


def test_pagination_config_is_validated() -> None:
    bad: list[dict[str, Any]] = [
        {"type": "cursor"},
        {"type": "cursor", "cursor_param": "c"},
        {"type": "next_url"},
        {"type": "page", "max_pages": 1001},
        {"type": "page", "max_items": 100_001},
        {"type": "page", "page_size": 0},
        {"type": "page", "page_param": "a b"},
        {"type": "page", "start_page": 5},
        {"type": "weird"},
        {"type": "page", "extra": 1},
    ]
    for config in bad:
        with pytest.raises(ValidationError):
            PaginationConfig.model_validate(config)
    assert PaginationConfig().max_pages == 200


def test_with_query_replaces_existing_parameters() -> None:
    assert with_query(f"{BASE}?page=1&x=2", {"page": 3}) == f"{BASE}?x=2&page=3"
