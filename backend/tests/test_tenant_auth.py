from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import generate_key_pair, hash_secret
from app.db.session import SessionFactory
from app.models import ApiKey
from tests.helpers import make_tenant


def test_generate_key_pair_has_expected_prefixes_and_unique_values() -> None:
    public_a, secret_a = generate_key_pair()
    public_b, secret_b = generate_key_pair()

    assert public_a.startswith("pk_") and secret_a.startswith("sk_")
    assert public_a != public_b and secret_a != secret_b


def test_hash_secret_is_deterministic_and_hides_the_secret() -> None:
    assert hash_secret("sk_x") == hash_secret("sk_x")
    assert "sk_x" not in hash_secret("sk_x")


async def test_me_returns_tenant_for_valid_secret_key(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {issued.secret_key}"})

    assert response.status_code == 200
    assert response.json()["slug"] == "acme"
    assert response.json()["public_key"] == issued.public_key
    assert issued.secret_key not in response.text


async def test_me_rejects_unknown_wrong_type_and_missing_keys(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    for headers in (
        {"Authorization": "Bearer sk_does-not-exist"},
        {"Authorization": f"Bearer {issued.public_key}"},
        {"Authorization": issued.secret_key},
        {},
    ):
        response = await client.get("/api/v1/me", headers=headers)
        assert response.status_code == 401


async def test_secret_is_not_stored_in_plain_text(client: AsyncClient) -> None:
    issued = await make_tenant("acme")

    async with SessionFactory() as session:
        stored = (await session.scalars(select(ApiKey))).one()

    assert stored.secret_hash != issued.secret_key
    assert stored.secret_hash == hash_secret(issued.secret_key)
