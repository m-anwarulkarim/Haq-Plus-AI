from httpx import AsyncClient


async def test_allowed_origin_can_read_the_retry_after_header(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "Retry-After" in response.headers["access-control-expose-headers"]


async def test_unknown_origin_gets_no_cors_grant(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health", headers={"Origin": "https://evil.example"})

    assert "access-control-allow-origin" not in response.headers


async def test_preflight_only_allows_the_headers_the_widget_needs(client: AsyncClient) -> None:
    response = await client.options(
        "/api/v1/chat",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-public-key,content-type",
        },
    )

    assert response.status_code == 200
    assert "X-Public-Key" in response.headers["access-control-allow-headers"]
