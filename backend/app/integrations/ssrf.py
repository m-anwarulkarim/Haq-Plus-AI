import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeUrlError(ValueError):
    """Raised when a tenant-supplied URL must not be fetched by the server."""


def _is_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast


async def resolve_public_address(url: str, *, allow_private: bool) -> str | None:
    """Validates the URL and returns the single IP the caller must connect to.

    Connecting to the returned address (instead of re-resolving the hostname) closes the
    DNS-rebinding window between this check and the request. Returns None when private
    targets are explicitly allowed (development only), in which case no pinning is needed.
    """
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise UnsafeUrlError("URL must start with http:// or https:// and include a host")
    if parts.username or parts.password:
        raise UnsafeUrlError("URL must not contain credentials")
    if allow_private:
        return None

    try:
        literal = ipaddress.ip_address(parts.hostname)
    except ValueError:
        literal = None
    if literal is not None:
        if _is_blocked(literal):
            raise UnsafeUrlError("URL points to a non-public address")
        return str(literal)

    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo, parts.hostname, port, type=socket.SOCK_STREAM
        )
    except socket.gaierror as exc:
        raise UnsafeUrlError("Host cannot be resolved") from exc

    addresses = [str(info[4][0]).split("%", 1)[0] for info in infos]
    if not addresses or any(_is_blocked(ipaddress.ip_address(a)) for a in addresses):
        raise UnsafeUrlError("URL points to a non-public address")
    return addresses[0]


async def assert_public_url(url: str, *, allow_private: bool) -> None:
    await resolve_public_address(url, allow_private=allow_private)
