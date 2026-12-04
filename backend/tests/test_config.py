import pytest
from pydantic import ValidationError

from app.core.config import Settings

BASE = {"database_url": "postgresql+asyncpg://u:p@db/x", "encryption_key": "k", "admin_secret": "s" * 32}


def test_production_refuses_private_integration_urls() -> None:
    with pytest.raises(ValidationError, match="ALLOW_PRIVATE_INTEGRATION_URLS"):
        Settings(_env_file=None, environment="production", allow_private_integration_urls=True, **BASE)


def test_development_may_allow_private_integration_urls() -> None:
    settings = Settings(_env_file=None, environment="development", allow_private_integration_urls=True, **BASE)

    assert settings.allow_private_integration_urls and not settings.is_production


def test_environment_defaults_to_production_so_missing_config_fails_safe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ENVIRONMENT", raising=False)

    assert Settings(_env_file=None, **BASE).is_production


def test_production_refuses_open_access() -> None:
    with pytest.raises(ValidationError, match="OPEN_ACCESS"):
        Settings(_env_file=None, environment="production", open_access=True, **BASE)


@pytest.mark.parametrize("secret", [None, "", "too-short"])
def test_production_requires_a_long_admin_secret(secret: str | None) -> None:
    base = {**BASE, "admin_secret": secret}

    with pytest.raises(ValidationError, match="ADMIN_SECRET"):
        Settings(_env_file=None, environment="production", **base)


def test_development_may_run_open_without_an_admin_secret() -> None:
    base = {**BASE, "admin_secret": None}

    settings = Settings(_env_file=None, environment="development", open_access=True, **base)

    assert settings.open_access and settings.admin_secret is None


def test_limiter_forgets_idle_keys_so_random_keys_cannot_grow_memory(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.core import rate_limit

    monkeypatch.setattr(rate_limit, "MAX_TRACKED_KEYS", 3)
    limiter = rate_limit.SlidingWindowLimiter(5, window=0.01)
    for index in range(10):
        limiter.retry_after(f"key-{index}")
    import time

    time.sleep(0.02)
    limiter.retry_after("fresh")

    assert len(limiter._hits) <= 2
