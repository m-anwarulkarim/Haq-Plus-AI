from typing import Any

import pytest
from httpx import AsyncClient
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select

from app.agents import runtime as runtime_module
from app.agents.llm_resilience import (
    FailureKind,
    LlmBusyError,
    LlmUnavailableError,
    NamedModel,
    ResilientLlm,
    classify,
)
from app.agents.runtime import ChatRuntime, LlmNotConfiguredError, get_chat_runtime
from app.core.config import Settings
from app.db.session import SessionFactory
from app.models import Conversation
from tests.fake_llm import call, say
from tests.helpers import make_tenant
from tests.test_chat_flow import send

SECRET_TEXT = "RAW-PROVIDER-TEXT key=AIzaSyDONOTLEAKTHISKEY0123456789"


class ProviderError(Exception):
    def __init__(self, status_code: int, message: str = SECRET_TEXT) -> None:
        super().__init__(message)
        self.status_code = status_code


class Seq:
    """A model that answers (or fails) from a list, one outcome per call."""

    def __init__(self, *outcomes: Any) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0
        self.bound_with: Any = None
        self.seen: list[Any] = []

    def bind_tools(self, tools: Any, **kwargs: Any) -> "Seq":
        self.bound_with = tools
        return self

    async def ainvoke(self, messages: Any, **kwargs: Any) -> Any:
        self.calls += 1
        self.seen.append(list(messages))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def chain(*models: Seq) -> tuple[ResilientLlm, list[float]]:
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    named = [NamedModel(f"p:m{i}", m) for i, m in enumerate(models)]
    return ResilientLlm(named, sleep=sleep, jitter=lambda: 0.0), slept


def test_classification_separates_quota_transient_and_fatal() -> None:
    assert classify(ProviderError(429)).kind is FailureKind.QUOTA
    assert classify(RuntimeError("429 RESOURCE_EXHAUSTED: quota")).kind is FailureKind.QUOTA
    assert classify(ProviderError(503)).kind is FailureKind.TRANSIENT
    assert classify(TimeoutError()).kind is FailureKind.TRANSIENT
    assert classify(ConnectionError("reset")).kind is FailureKind.TRANSIENT
    assert classify(ProviderError(401)).kind is FailureKind.FATAL
    assert classify(ProviderError(400)).kind is FailureKind.FATAL
    assert classify(ValueError("bug")).kind is FailureKind.FATAL


def test_retry_delay_is_read_from_the_provider_message() -> None:
    failure = classify(ProviderError(429, "RESOURCE_EXHAUSTED. Please retry in 38.5s."))

    assert failure.retry_after == 39


async def test_quota_goes_straight_to_the_next_model_without_retrying() -> None:
    primary, backup = Seq(ProviderError(429)), Seq(say("from backup"))
    llm, slept = chain(primary, backup)

    reply = await llm.ainvoke(["hi"])

    assert reply.content == "from backup" and primary.calls == 1 and slept == []


async def test_transient_errors_are_retried_on_the_same_model_first() -> None:
    primary, backup = Seq(ProviderError(503), ProviderError(503), say("recovered")), Seq()
    llm, slept = chain(primary, backup)

    reply = await llm.ainvoke(["hi"])

    assert reply.content == "recovered" and primary.calls == 3 and backup.calls == 0
    assert slept == [1.0, 2.0]


async def test_exhausted_retries_fall_back_and_total_wait_is_capped() -> None:
    primary = Seq(ProviderError(503), ProviderError(503), ProviderError(503))
    backup = Seq(say("ok"))
    llm, slept = chain(primary, backup)

    assert (await llm.ainvoke(["hi"])).content == "ok"
    assert sum(slept) <= 6.0


async def test_auth_and_invalid_request_errors_never_fall_back() -> None:
    for status_code in (400, 401, 403):
        primary, backup = Seq(ProviderError(status_code)), Seq(say("nope"))
        llm, _ = chain(primary, backup)

        with pytest.raises(LlmUnavailableError):
            await llm.ainvoke(["hi"])
        assert backup.calls == 0


async def test_all_models_over_quota_report_busy_with_the_provider_delay() -> None:
    llm, _ = chain(
        Seq(ProviderError(429, "quota. retry in 120s")), Seq(ProviderError(429, "quota. retry in 30s"))
    )

    with pytest.raises(LlmBusyError) as caught:
        await llm.ainvoke(["hi"])

    assert caught.value.retry_after == 30


async def test_busy_defaults_to_sixty_seconds_without_a_provider_hint() -> None:
    llm, _ = chain(Seq(ProviderError(429, "slow down")))

    with pytest.raises(LlmBusyError) as caught:
        await llm.ainvoke(["hi"])

    assert caught.value.retry_after == 60


async def test_persistent_outage_is_unavailable_not_busy() -> None:
    llm, _ = chain(Seq(*[ProviderError(503)] * 3))

    with pytest.raises(LlmUnavailableError):
        await llm.ainvoke(["hi"])


async def test_tools_are_bound_to_every_model_so_tool_calls_work_via_a_fallback() -> None:
    primary, backup = Seq(ProviderError(429)), Seq(call("search_products", {"query": "x"}))
    llm, _ = chain(primary, backup)

    bound = llm.bind_tools(["TOOLS"])
    reply = await bound.ainvoke(["hi"])

    assert primary.bound_with == ["TOOLS"] and backup.bound_with == ["TOOLS"]
    assert reply.tool_calls[0]["name"] == "search_products"


def test_settings_parse_a_comma_separated_fallback_list(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_FALLBACK_MODELS", raising=False)
    base = {"database_url": "postgresql+asyncpg://u:p@db/x", "encryption_key": "k", "environment": "test"}

    parsed = Settings(_env_file=None, llm_fallback_models=" a:one, b:two ,,a:one", **base)

    assert parsed.llm_fallback_models == ["a:one", "b:two"]
    assert Settings(_env_file=None, **base).llm_fallback_models == []
    with pytest.raises(ValueError, match="provider:model"):
        Settings(_env_file=None, llm_fallback_models="gemini-flash", **base)


def test_fallback_without_an_api_key_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "g-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    built: list[str] = []

    def fake_init(name: str, **kwargs: Any) -> Seq:
        built.append(name)
        return Seq()

    monkeypatch.setattr(runtime_module, "init_chat_model", fake_init)
    monkeypatch.setattr(
        runtime_module,
        "get_settings",
        lambda: Settings(
            _env_file=None, database_url="postgresql+asyncpg://u:p@db/x", encryption_key="k",
            environment="test", llm_model="google_genai:primary",
            llm_fallback_models="anthropic:claude-x,google_genai:second",
        ),
    )  # fmt: skip

    llm = ChatRuntime(checkpointer=InMemorySaver(), store=None).get_llm()

    assert built == ["google_genai:primary", "google_genai:second"]
    assert llm.names == ["google_genai:primary", "google_genai:second"]


def test_a_configured_fallback_keeps_the_assistant_available_without_the_primary_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key")
    monkeypatch.setattr(runtime_module, "init_chat_model", lambda name, **kw: Seq())
    settings = Settings(
        _env_file=None, database_url="postgresql+asyncpg://u:p@db/x", encryption_key="k",
        environment="test", llm_model="google_genai:primary", llm_fallback_models="anthropic:claude-x",
    )  # fmt: skip
    monkeypatch.setattr(runtime_module, "get_settings", lambda: settings)

    assert ChatRuntime(checkpointer=InMemorySaver(), store=None).get_llm().names == ["anthropic:claude-x"]

    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    with pytest.raises(LlmNotConfiguredError):
        ChatRuntime(checkpointer=InMemorySaver(), store=None).get_llm()


def install(*models: Seq) -> tuple[ResilientLlm, list[float]]:
    from app.main import app

    llm, slept = chain(*models)
    runtime = ChatRuntime(checkpointer=InMemorySaver(), store=None, _llm=llm)
    app.dependency_overrides[get_chat_runtime] = lambda: runtime
    return llm, slept


async def test_quota_everywhere_answers_503_with_retry_after_and_a_code(
    client: AsyncClient,
) -> None:
    issued = await make_tenant("acme")
    install(Seq(ProviderError(429, "retry in 17s")), Seq(ProviderError(429)))

    response = await send(client, issued, "hi")

    assert response.status_code == 503
    assert response.headers["Retry-After"] == "17"
    assert response.json() == {
        "detail": "The assistant is busy right now. Please try again in a moment.",
        "code": "assistant_busy",
    }
    assert "AIza" not in response.text and "RAW-PROVIDER" not in response.text


async def test_chat_uses_the_provider_delay_for_retry_after(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    install(Seq(ProviderError(429, "retry in 17s")))

    response = await send(client, issued, "hi")

    assert response.headers["Retry-After"] == "17"


async def test_other_provider_failures_answer_502_without_leaking_text(client: AsyncClient) -> None:
    issued = await make_tenant("acme")
    install(Seq(ProviderError(401)))

    response = await send(client, issued, "hi")

    assert response.status_code == 502
    assert response.json() == {
        "detail": "The assistant is temporarily unavailable",
        "code": "assistant_unavailable",
    }
    assert "AIza" not in response.text


async def test_not_configured_keeps_503_and_gets_a_code(client: AsyncClient) -> None:
    from app.main import app

    issued = await make_tenant("acme")
    app.dependency_overrides[get_chat_runtime] = lambda: ChatRuntime(checkpointer=InMemorySaver(), store=None)

    response = await send(client, issued, "hi")

    assert response.status_code == 503 and response.json()["code"] == "assistant_not_configured"


async def test_a_failed_turn_leaves_the_conversation_usable_and_records_nothing_twice(
    client: AsyncClient,
) -> None:
    issued = await make_tenant("acme")
    model = Seq(say("Hello!"), ProviderError(429), say("Still here"))
    install(model)
    first = await send(client, issued, "hi")
    conversation_id = first.json()["conversation_id"]

    failed = await send(client, issued, "red shirt please", conversation_id)
    retried = await send(client, issued, "red shirt please", conversation_id)

    assert failed.status_code == 503
    assert retried.status_code == 200 and retried.json()["reply"] == "Still here"
    humans = [m.content for m in model.seen[-1] if isinstance(m, HumanMessage)]
    assert humans == ["hi", "red shirt please"]
    async with SessionFactory() as session:
        count = await session.scalar(select(Conversation.message_count))
    assert count == 4


async def test_chat_and_image_share_one_error_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.api import assistant_errors
    from app.api.v1.chat_support import run_chat_turn
    from app.services import chat_service

    async def busy(**kwargs: Any) -> None:
        raise LlmBusyError(42)

    monkeypatch.setattr(chat_service, "run_turn", busy)

    with pytest.raises(assistant_errors.AssistantError) as caught:
        await run_chat_turn(
            session=None, runtime=None, tenant_id=None, customer_ref="x", conversation_id=None, message="hi"  # type: ignore[arg-type]
        )

    assert caught.value.status_code == 503 and caught.value.retry_after == 42


async def test_admin_system_lists_fallback_names_and_reflects_their_keys(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings
    from app.main import app
    from tests.helpers import admin

    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={"llm_model": "google_genai:a", "llm_fallback_models": ["anthropic:b"]}
    )
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    without_keys = await client.get("/api/v1/admin/system", headers=admin())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    with_fallback_key = await client.get("/api/v1/admin/system", headers=admin())

    assert without_keys.json()["llm_fallback_models"] == ["anthropic:b"]
    assert without_keys.json()["llm_configured"] is False
    assert with_fallback_key.json()["llm_configured"] is True
