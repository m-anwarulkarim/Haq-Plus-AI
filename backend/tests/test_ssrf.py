import pytest

from app.integrations.ssrf import UnsafeUrlError, assert_public_url


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/products",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.5/api",
        "http://192.168.1.10/api",
        "http://[::1]/api",
        "http://[::ffff:10.0.0.1]/api",
        "http://0.0.0.0/api",
        "http://100.64.0.1/api",
        "http://198.18.0.1/api",
        "http://[fd00::1]/api",
    ],
)
async def test_blocks_non_public_addresses(url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        await assert_public_url(url, allow_private=False)


@pytest.mark.parametrize(
    "url", ["ftp://93.184.216.34/file", "file:///etc/passwd", "http:///nohost", "https://user:pw@93.184.216.34/"]
)
async def test_blocks_bad_schemes_and_credentials_even_when_private_allowed(url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        await assert_public_url(url, allow_private=True)


async def test_allows_public_ip_literal() -> None:
    await assert_public_url("https://93.184.216.34/products", allow_private=False)


async def test_allows_private_address_only_when_explicitly_enabled() -> None:
    await assert_public_url("http://127.0.0.1:8000/x", allow_private=True)
