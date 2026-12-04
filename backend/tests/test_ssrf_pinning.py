import socket
from typing import Any

import httpx
import pytest

from app.integrations import client
from app.integrations.ssrf import UnsafeUrlError, resolve_public_address

PUBLIC_IP = "93.184.216.34"


def fake_dns(*addresses: str) -> Any:
    def getaddrinfo(host: str, port: int, **kwargs: Any) -> list[tuple[Any, ...]]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port)) for a in addresses]

    return getaddrinfo


async def test_hostname_resolving_to_a_public_address_returns_that_exact_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns(PUBLIC_IP))

    assert await resolve_public_address("https://store.example.com/x", allow_private=False) == PUBLIC_IP


async def test_hostname_with_any_private_answer_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", fake_dns(PUBLIC_IP, "169.254.169.254"))

    with pytest.raises(UnsafeUrlError):
        await resolve_public_address("https://store.example.com/x", allow_private=False)


async def test_unresolvable_host_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing(*args: Any, **kwargs: Any) -> None:
        raise socket.gaierror("nope")

    monkeypatch.setattr(socket, "getaddrinfo", failing)

    with pytest.raises(UnsafeUrlError):
        await resolve_public_address("https://missing.example.com/", allow_private=False)


async def test_private_targets_are_not_pinned_when_explicitly_allowed() -> None:
    assert await resolve_public_address("http://backend:8000/x", allow_private=True) is None


async def test_requests_connect_to_the_validated_ip_but_keep_host_and_sni(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    async def resolver(url: str, *, allow_private: bool) -> str:
        return PUBLIC_IP

    monkeypatch.setattr(client, "resolve_public_address", resolver)
    monkeypatch.setattr(
        client, "build_http_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )

    result = await client.fetch_json("https://store.example.com:8443/api/p?x=1", {"Authorization": "tok"})

    request = seen[0]
    assert result == {"ok": True}
    assert (request.url.host, request.url.port, request.url.path, request.url.query) == (
        PUBLIC_IP,
        8443,
        "/api/p",
        b"x=1",
    )
    assert request.headers["host"] == "store.example.com:8443"
    assert request.headers["authorization"] == "tok"
    assert request.extensions["sni_hostname"] == "store.example.com"


async def test_ipv6_addresses_are_bracketed_when_pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    async def resolver(url: str, *, allow_private: bool) -> str:
        return "2606:2800:220:1:248:1893:25c8:1946"

    monkeypatch.setattr(client, "resolve_public_address", resolver)

    target = await client._prepare("http://store.example.com/x", {})

    assert target.url == "http://[2606:2800:220:1:248:1893:25c8:1946]/x"
    assert target.headers["Host"] == "store.example.com"
    assert target.extensions == {}
