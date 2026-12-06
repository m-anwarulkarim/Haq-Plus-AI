import logging
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from fastapi import Request
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.base import BaseStore
from langgraph.store.postgres.aio import AsyncPostgresStore
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.agents.embeddings import TEXT_DIMENSIONS, FastEmbedEmbeddings
from app.agents.llm_resilience import ChatLlm, NamedModel, ResilientLlm
from app.core.config import get_settings

PROVIDER_KEY_ENV = {
    "anthropic": "ANTHROPIC_API_KEY",
    "google_genai": "GOOGLE_API_KEY",
}


logger = logging.getLogger(__name__)

PROVIDER_CLIENT_OPTIONS: dict[str, dict[str, int]] = {
    # Our own retry policy replaces the SDK's (google treats 0 as "default", so 1 means one attempt).
    "google_genai": {"max_retries": 1, "timeout": 40},
    "anthropic": {"max_retries": 0, "timeout": 40},
}
_warned_models: set[str] = set()


class LlmNotConfiguredError(Exception):
    """No usable LLM credentials are configured."""


def llm_is_configured(model: str) -> bool:
    required_key = PROVIDER_KEY_ENV.get(model.partition(":")[0])
    return required_key is None or bool(os.environ.get(required_key))


def configured_llm_models(model: str, fallbacks: list[str]) -> list[str]:
    """The primary then fallback models whose provider has credentials; others are skipped (logged once)."""
    usable: list[str] = []
    for name in dict.fromkeys([model, *fallbacks]):
        if llm_is_configured(name):
            usable.append(name)
        elif name not in _warned_models:
            _warned_models.add(name)
            logger.warning("LLM model %s skipped: %s is not set", name, PROVIDER_KEY_ENV[name.partition(":")[0]])
    return usable


def _build_model(name: str, *, ollama_base_url: str | None = None) -> NamedModel | None:
    provider = name.partition(":")[0]
    options: dict[str, object] = dict(PROVIDER_CLIENT_OPTIONS.get(provider, {}))
    if provider == "ollama":
        if ollama_base_url:
            options["base_url"] = ollama_base_url
        options["num_predict"] = 1024
    else:
        options["max_tokens"] = 1024
    try:
        return NamedModel(name, init_chat_model(name, temperature=0.2, **options))
    except Exception:
        logger.exception("LLM model %s could not be created and is skipped", name)
        return None


@dataclass
class ChatRuntime:
    checkpointer: BaseCheckpointSaver
    store: BaseStore | None
    _llm: ChatLlm | None = field(default=None, repr=False)
    _llm_signature: tuple[str, tuple[str, ...], str] | None = field(default=None, repr=False)

    def invalidate_llm(self) -> None:
        self._llm = None
        self._llm_signature = None

    def get_llm(
        self,
        *,
        llm_model: str | None = None,
        llm_fallback_models: list[str] | None = None,
        ollama_base_url: str | None = None,
    ) -> ChatLlm:
        if self._llm is not None and self._llm_signature is None:
            return self._llm
        settings = get_settings()
        target_model = llm_model or settings.llm_model
        target_fallbacks = (
            list(llm_fallback_models)
            if llm_fallback_models is not None
            else list(settings.llm_fallback_models)
        )
        target_ollama_url = ollama_base_url or settings.ollama_base_url
        sig = (target_model, tuple(target_fallbacks), target_ollama_url)
        if self._llm is None or self._llm_signature != sig:
            names = configured_llm_models(target_model, target_fallbacks)
            if not names:
                required_key = PROVIDER_KEY_ENV.get(target_model.partition(":")[0], "LLM credentials")
                raise LlmNotConfiguredError(f"{required_key} is not set")
            models = [
                built
                for name in names
                if (built := _build_model(name, ollama_base_url=target_ollama_url))
            ]
            if not models:
                raise LlmNotConfiguredError("No configured LLM model could be created")
            self._llm = ResilientLlm(models)
            self._llm_signature = sig
        return self._llm


@asynccontextmanager
async def build_runtime() -> AsyncIterator[ChatRuntime]:
    settings = get_settings()
    if settings.environment == "test":
        yield ChatRuntime(checkpointer=InMemorySaver(), store=None)
        return

    conninfo = re.sub(r"^postgresql\+\w+://", "postgresql://", settings.database_url)
    pool = AsyncConnectionPool(
        conninfo,
        max_size=settings.agent_pool_size,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=False,
    )
    await pool.open()
    try:
        checkpointer = AsyncPostgresSaver(pool)
        await checkpointer.setup()
        store = AsyncPostgresStore(
            pool,
            index={
                "dims": TEXT_DIMENSIONS,
                "embed": FastEmbedEmbeddings(),
                "fields": ["content"],
            },
        )
        await store.setup()
        yield ChatRuntime(checkpointer=checkpointer, store=store)
    finally:
        await pool.close()


def get_chat_runtime(request: Request) -> ChatRuntime:
    return request.app.state.chat_runtime
