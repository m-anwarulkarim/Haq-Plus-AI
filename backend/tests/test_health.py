from collections.abc import AsyncIterator

from httpx import ASGITransport, AsyncClient

from app.db.session import get_session
from app.main import app


class StubSession:
    async def execute(self, *_args: object, **_kwargs: object) -> None:
        return None


async def stub_session() -> AsyncIterator[StubSession]:
    yield StubSession()


async def test_health_returns_ok_when_database_responds() -> None:
    app.dependency_overrides[get_session] = stub_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
