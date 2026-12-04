import io
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import func, select

from app.agents.runtime import ChatRuntime, get_chat_runtime
from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import SessionFactory
from app.integrations.image_embedder import get_image_embedder
from app.models import Product
from app.services import image_search_service
from tests.fake_embedder import COLOURS, ColourEmbedder, make_image
from tests.fake_llm import ScriptedChat, say
from tests.helpers import MAPPING, bearer, integration_body, make_tenant, storefront

IMG_MAPPING = {**MAPPING, "image_url": "img"}
CATALOG = [
    {"id": "r", "title": "Red Tee", "cost": 450, "img": "https://cdn.test/red.png"},
    {"id": "b", "title": "Blue Tee", "cost": 450, "img": "https://cdn.test/blue.png"},
    {"id": "g", "title": "Green Cap", "cost": 250, "img": "https://cdn.test/green.png"},
]
IMAGES = {
    "/red.png": make_image(COLOURS["red"]),
    "/blue.png": make_image(COLOURS["blue"]),
    "/green.png": make_image(COLOURS["green"]),
}


def store_handler(images: dict[str, bytes | httpx.Response] | None = None, products: list[dict] | None = None):
    served = IMAGES if images is None else images
    items = CATALOG if products is None else products

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/products":
            return httpx.Response(200, json={"data": {"products": items}})
        body = served.get(request.url.path)
        if isinstance(body, httpx.Response):
            return body
        if body is None:
            return httpx.Response(404)
        return httpx.Response(200, content=body, headers={"content-type": "image/png"})

    return handler


@pytest.fixture
def embedder() -> Iterator[ColourEmbedder]:
    from app.main import app

    fake = ColourEmbedder()
    app.dependency_overrides[get_image_embedder] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
def llm() -> Iterator[ScriptedChat]:
    from app.main import app

    model = ScriptedChat(script=[say("Here you go.")] * 5)
    runtime = ChatRuntime(checkpointer=InMemorySaver(), store=None, _llm=model)
    app.dependency_overrides[get_chat_runtime] = lambda: runtime
    yield model


async def connect(client: AsyncClient, store: Callable[..., None], issued: Any, handler: Any = None) -> httpx.Response:
    store(handler or store_handler())
    body = integration_body(
        products_url="https://cdn.test/products",
        products_mapping=IMG_MAPPING,
        auth_token="",
    )
    await client.put("/api/v1/integrations", json=body, headers=bearer(issued))
    return await client.post("/api/v1/integrations/sync", headers=bearer(issued))


async def chat_image(client: AsyncClient, issued: Any, data: bytes, **form: str) -> httpx.Response:
    fields = {"customer_ref": "cust-0001-abcdefgh", **form}
    return await client.post(
        "/api/v1/chat/image",
        data=fields,
        files={"image": ("../../evil.png", io.BytesIO(data), "image/png")},
        headers=storefront(issued),
    )


def last_human(model: ScriptedChat) -> str:
    return next(str(m.content) for m in reversed(model.seen[0]) if isinstance(m, HumanMessage))


async def status_of(client: AsyncClient, issued: Any) -> dict[str, int]:
    return (await client.get("/api/v1/products/index-status", headers=bearer(issued))).json()


async def test_sync_triggers_background_indexing(client: AsyncClient, store: Any, embedder: ColourEmbedder) -> None:
    issued = await make_tenant("acme")

    sync = await connect(client, store, issued)

    assert sync.status_code == 200
    assert await status_of(client, issued) == {"indexed": 3, "pending": 0, "failed_or_without_image": 0}
    assert embedder.image_calls == 3


async def test_red_photo_puts_red_product_first_in_a_tool_free_user_turn(
    client: AsyncClient, store: Any, embedder: ColourEmbedder, llm: ScriptedChat
) -> None:
    issued = await make_tenant("acme")
    await connect(client, store, issued)

    response = await chat_image(client, issued, make_image((200, 40, 40), "JPEG"), message="this one?")

    assert response.status_code == 200 and response.json()["reply"] == "Here you go."
    text = last_human(llm)
    assert text.startswith("this one?")
    lines = [ln for ln in text.splitlines() if ln.startswith("1. ")]
    assert "name=Red Tee" in lines[0] and "price=450.00 BDT" in lines[0]
    assert "Blue Tee" not in text and "Green Cap" not in text


async def test_no_close_match_tells_the_model(
    client: AsyncClient, store: Any, embedder: ColourEmbedder, llm: ScriptedChat
) -> None:
    issued = await make_tenant("acme")
    await connect(client, store, issued)

    response = await chat_image(client, issued, make_image((240, 240, 30)))

    assert response.status_code == 200
    assert "no close match" in last_human(llm) and "product_id=" not in last_human(llm)


async def test_other_tenants_identical_product_never_appears(
    client: AsyncClient, store: Any, embedder: ColourEmbedder, llm: ScriptedChat
) -> None:
    acme = await make_tenant("acme")
    rival = await make_tenant("rival")
    await connect(client, store, acme)
    await connect(client, store, rival)

    async with SessionFactory() as session:
        rival_ids = {str(i) for i in await session.scalars(select(Product.id).where(Product.tenant_id == rival.tenant.id))}
        hits = await image_search_service.search_similar_products(
            session, acme.tenant.id, await embedder.embed_image(IMAGES["/red.png"])
        )
    await chat_image(client, acme, IMAGES["/red.png"])

    assert [h.product.name for h in hits] == ["Red Tee"]
    assert not any(pid in last_human(llm) for pid in rival_ids)


async def test_inactive_products_are_not_returned(client: AsyncClient, store: Any, embedder: ColourEmbedder) -> None:
    issued = await make_tenant("acme")
    await connect(client, store, issued)
    await connect(client, store, issued, store_handler(products=[CATALOG[1]]))

    async with SessionFactory() as session:
        hits = await image_search_service.search_similar_products(
            session, issued.tenant.id, await embedder.embed_image(IMAGES["/red.png"])
        )

    assert hits == []


async def test_threshold_controls_what_matches(client: AsyncClient, store: Any, embedder: ColourEmbedder) -> None:
    issued = await make_tenant("acme")
    await connect(client, store, issued)
    vector = await embedder.embed_image(IMAGES["/red.png"])

    async with SessionFactory() as session:
        strict = await image_search_service.search_similar_products(session, issued.tenant.id, vector, max_distance=0.0001)
        loose = await image_search_service.search_similar_products(session, issued.tenant.id, vector, max_distance=2.0, limit=2)
        with pytest.raises(ValueError):
            await image_search_service.search_similar_products(session, issued.tenant.id, [0.1])

    assert [h.product.name for h in strict] == ["Red Tee"] and strict[0].similarity == pytest.approx(1.0)
    assert len(loose) == 2 and loose[0].similarity >= loose[1].similarity


async def test_bad_images_are_skipped_without_breaking_the_batch(
    client: AsyncClient, store: Any, embedder: ColourEmbedder
) -> None:
    issued = await make_tenant("acme")
    images: dict[str, bytes | httpx.Response] = {
        "/red.png": IMAGES["/red.png"],
        "/blue.png": b"garbage not an image",
        "/green.png": httpx.Response(200, content=b"<html>", headers={"content-type": "text/html"}),
    }

    await connect(client, store, issued, store_handler(images))

    assert await status_of(client, issued) == {"indexed": 1, "pending": 2, "failed_or_without_image": 0}


async def test_ssrf_blocked_and_oversized_image_urls_are_skipped(
    client: AsyncClient, store: Any, embedder: ColourEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.integrations.ssrf import UnsafeUrlError

    issued = await make_tenant("acme")
    await connect(client, store, issued, store_handler(images={}))
    assert (await status_of(client, issued))["pending"] == 3

    async def guard(url: str, *, allow_private: bool) -> None:
        if "red" in url:
            raise UnsafeUrlError("URL points to a non-public address")

    monkeypatch.setattr("app.integrations.client.resolve_public_address", guard)
    huge = httpx.Response(200, content=b"x" * 5_000_100, headers={"content-type": "image/png"})
    store(store_handler(images={"/blue.png": IMAGES["/blue.png"], "/green.png": huge}))

    result = await client.post("/api/v1/products/index-images", headers=bearer(issued))

    assert result.json() == {"indexed": 1, "failed": 2, "remaining": 2}


async def test_index_images_endpoint_reports_counts(client: AsyncClient, store: Any, embedder: ColourEmbedder) -> None:
    issued = await make_tenant("acme")
    await connect(client, store, issued)
    async with SessionFactory() as session:
        await session.execute(Product.__table__.update().values(image_embedding=None))
        await session.commit()
    assert (await status_of(client, issued))["pending"] == 3

    result = await client.post("/api/v1/products/index-images?limit=2", headers=bearer(issued))

    assert result.json() == {"indexed": 2, "failed": 0, "remaining": 1}
    assert await status_of(client, issued) == {"indexed": 2, "pending": 1, "failed_or_without_image": 0}


async def test_changed_image_url_is_reindexed(client: AsyncClient, store: Any, embedder: ColourEmbedder) -> None:
    issued = await make_tenant("acme")
    await connect(client, store, issued)
    swapped = [{**CATALOG[0], "img": "https://cdn.test/blue.png"}]
    await connect(client, store, issued, store_handler(products=swapped))

    async with SessionFactory() as session:
        hits = await image_search_service.search_similar_products(
            session, issued.tenant.id, await embedder.embed_image(IMAGES["/blue.png"])
        )

    assert [h.product.name for h in hits] == ["Red Tee"]


async def test_products_without_images_are_counted(client: AsyncClient, store: Any, embedder: ColourEmbedder) -> None:
    issued = await make_tenant("acme")
    plain = [CATALOG[0], {"id": "x", "title": "No Photo", "cost": 5}]

    await connect(client, store, issued, store_handler(products=plain))

    assert await status_of(client, issued) == {"indexed": 1, "pending": 0, "failed_or_without_image": 1}


async def test_endpoints_require_authentication(client: AsyncClient, embedder: ColourEmbedder) -> None:
    files = {"image": ("a.png", io.BytesIO(IMAGES["/red.png"]), "image/png")}

    chat = await client.post("/api/v1/chat/image", data={"customer_ref": "c"}, files=files)
    index = await client.post("/api/v1/products/index-images")
    status = await client.get("/api/v1/products/index-status")
    wrong_key = await client.post(
        "/api/v1/chat/image", data={"customer_ref": "c"}, files=files, headers={"Authorization": "Bearer sk_x"}
    )

    assert [chat.status_code, index.status_code, status.status_code, wrong_key.status_code] == [401] * 4


@pytest.mark.parametrize(
    ("data", "fields", "expected"),
    [
        (make_image(COLOURS["red"], "GIF"), {}, 415),
        (make_image(COLOURS["red"], "BMP"), {}, 415),
        (b"corrupt", {}, 422),
        (IMAGES["/red.png"], {"customer_ref": "bad ref!"}, 422),
        (IMAGES["/red.png"], {"conversation_id": "nope"}, 422),
        (IMAGES["/red.png"], {"message": "x" * 2001}, 422),
        (IMAGES["/red.png"], {"conversation_id": str(uuid.uuid4())}, 404),
    ],
)
async def test_chat_image_rejects_bad_input(
    client: AsyncClient, embedder: ColourEmbedder, llm: ScriptedChat, data: bytes, fields: dict[str, str], expected: int
) -> None:
    issued = await make_tenant("acme")

    response = await chat_image(client, issued, data, **fields)

    assert response.status_code == expected


async def test_chat_image_rejects_oversized_upload_and_dimensions(
    client: AsyncClient, embedder: ColourEmbedder, llm: ScriptedChat, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings
    from app.services import image_validation

    issued = await make_tenant("acme")
    monkeypatch.setattr(get_settings(), "max_image_upload_bytes", 100)
    too_big = make_image(COLOURS["red"], "PNG", (300, 300))
    monkeypatch.setattr(image_validation, "MAX_IMAGE_SIDE", 16)

    big = await chat_image(client, issued, too_big)
    monkeypatch.setattr(get_settings(), "max_image_upload_bytes", 1_000_000)
    wide = await chat_image(client, issued, IMAGES["/red.png"])

    assert big.status_code == 413 and wide.status_code == 422
    assert embedder.image_calls == 0


async def test_chat_image_requires_a_file(client: AsyncClient, embedder: ColourEmbedder, llm: ScriptedChat) -> None:
    issued = await make_tenant("acme")

    response = await client.post(
        "/api/v1/chat/image", data={"customer_ref": "c"}, files={"other": ("a.png", b"x", "image/png")},
        headers=storefront(issued),
    )

    assert response.status_code == 422


async def test_chat_image_is_rate_limited_per_key(
    client: AsyncClient, embedder: ColourEmbedder, llm: ScriptedChat, monkeypatch: pytest.MonkeyPatch
) -> None:
    issued = await make_tenant("acme")
    limiter = SlidingWindowLimiter(2)
    monkeypatch.setattr("app.api.deps.get_storefront_limiter", lambda: limiter)

    statuses = [(await chat_image(client, issued, IMAGES["/red.png"])).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


async def test_embedder_failure_returns_503(client: AsyncClient, llm: ScriptedChat) -> None:
    from app.main import app

    class Broken:
        async def embed_image(self, data: bytes) -> list[float]:
            raise RuntimeError("model missing")

    app.dependency_overrides[get_image_embedder] = lambda: Broken()
    issued = await make_tenant("acme")

    response = await chat_image(client, issued, IMAGES["/red.png"])

    assert response.status_code == 503


async def test_fetch_bytes_rules(store: Any) -> None:
    from app.integrations.client import IntegrationError, fetch_bytes

    store(lambda r: {
        "/ok": httpx.Response(200, content=b"abc", headers={"content-type": "image/png; charset=x"}),
        "/text": httpx.Response(200, content=b"abc", headers={"content-type": "text/plain"}),
        "/redirect": httpx.Response(302, headers={"location": "http://127.0.0.1/"}),
        "/big": httpx.Response(200, content=b"x" * 50, headers={"content-type": "image/png"}),
    }[r.url.path])

    assert await fetch_bytes("https://cdn.test/ok", max_bytes=10) == b"abc"
    for path in ("/text", "/redirect", "/big"):
        with pytest.raises(IntegrationError):
            await fetch_bytes(f"https://cdn.test{path}", max_bytes=10)


async def test_count_helper_matches_db(client: AsyncClient) -> None:
    async with SessionFactory() as session:
        assert await session.scalar(select(func.count()).select_from(Product)) == 0
