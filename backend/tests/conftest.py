import base64
import os
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import httpx
import psycopg
import pytest
from httpx import ASGITransport, AsyncClient
from psycopg import sql

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "postgresql+asyncpg://test:test@localhost:5432/test"
os.environ.setdefault("ENCRYPTION_KEY", base64.urlsafe_b64encode(b"0" * 32).decode())
os.environ["ALLOW_PRIVATE_INTEGRATION_URLS"] = "false"
os.environ["OPEN_ACCESS"] = "false"
os.environ["ADMIN_SECRET"] = "test-admin-secret-0123456789abcdef"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GOOGLE_API_KEY"] = ""


def _sync_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1)


@pytest.fixture(scope="session")
def migrated_database() -> Iterator[str]:
    if not TEST_DATABASE_URL:
        message = "TEST_DATABASE_URL is not set"
        pytest.fail(message) if os.environ.get("CI") else pytest.skip(message)

    from alembic import command
    from alembic.config import Config

    url = _sync_url(TEST_DATABASE_URL)
    db_name = url.rsplit("/", 1)[1]
    if not db_name.endswith("_test"):
        pytest.fail(f"Refusing to run destructive tests on database '{db_name}': name must end with _test")
    admin_url = url.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(admin_url, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)).fetchone()
        if not exists:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))

    command.upgrade(Config("alembic.ini"), "head")
    yield url


@pytest.fixture
def clean_database(migrated_database: str) -> Iterator[None]:
    yield
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("TRUNCATE tenants, audit_logs CASCADE")


@pytest.fixture
async def client(clean_database: None) -> AsyncIterator[AsyncClient]:
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> Callable[[Callable[[httpx.Request], httpx.Response]], None]:
    """Replaces the outbound HTTP client so tenant 'store' APIs are served by a handler."""

    async def allow_all(url: str, *, allow_private: bool) -> None:
        return None

    monkeypatch.setattr("app.integrations.client.resolve_public_address", allow_all)
    monkeypatch.setattr("app.services.integration_service.assert_public_url", allow_all)

    def install(handler: Callable[[httpx.Request], httpx.Response]) -> None:
        monkeypatch.setattr(
            "app.integrations.client.build_http_client",
            lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        )

    return install


@pytest.fixture
def open_access() -> Iterator[None]:
    """Runs the app in open-access mode (no admin secret required)."""
    from app.core.config import get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={"open_access": True}
    )
    yield
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def runtime() -> Iterator[Any]:
    """In-memory agent runtime (checkpointer + store) installed for the app."""
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.store.memory import InMemoryStore

    from app.agents.runtime import ChatRuntime, get_chat_runtime
    from app.main import app

    chat_runtime = ChatRuntime(checkpointer=InMemorySaver(), store=InMemoryStore())
    app.dependency_overrides[get_chat_runtime] = lambda: chat_runtime
    yield chat_runtime
    app.dependency_overrides.pop(get_chat_runtime, None)


@pytest.fixture
def use_script() -> Iterator[Callable[[list[Any]], Any]]:
    """Installs a scripted chat model as the app's LLM; returns the model so tests can inspect it."""
    from langgraph.checkpoint.memory import InMemorySaver

    from app.agents.runtime import ChatRuntime, get_chat_runtime
    from app.main import app
    from tests.fake_llm import ScriptedChat

    def install(script: list[Any]) -> ScriptedChat:
        llm = ScriptedChat(script=script)
        runtime = ChatRuntime(checkpointer=InMemorySaver(), store=None, _llm=llm)
        app.dependency_overrides[get_chat_runtime] = lambda: runtime
        return llm

    yield install
    app.dependency_overrides.clear()
