import asyncio
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionFactory
from app.integrations.client import IntegrationError, fetch_bytes
from app.integrations.image_embedder import EMBEDDING_DIM, ImageEmbedder
from app.models import Product
from app.services.image_validation import InvalidImageError, validate_image

logger = logging.getLogger(__name__)

# Cosine distance = 1 - similarity. Real CLIP: same item ~0.85+, unrelated flat colours ~0.78-0.82.
MAX_COSINE_DISTANCE = 0.25
DEFAULT_SEARCH_LIMIT = 5
INDEX_CONCURRENCY = 4
DEFAULT_INDEX_LIMIT = 50
MAX_INDEX_LIMIT = 200

SessionFactoryType = Callable[[], AsyncSession]


@dataclass(frozen=True)
class SimilarProduct:
    product: Product
    similarity: float


@dataclass(frozen=True)
class IndexResult:
    indexed: int
    failed: int
    remaining: int


@dataclass(frozen=True)
class IndexStatus:
    indexed: int
    pending: int
    failed_or_without_image: int


async def search_similar_products(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    embedding: list[float],
    limit: int = DEFAULT_SEARCH_LIMIT,
    max_distance: float = MAX_COSINE_DISTANCE,
) -> list[SimilarProduct]:
    if len(embedding) != EMBEDDING_DIM:
        raise ValueError(f"Embedding must have {EMBEDDING_DIM} dimensions")
    distance = Product.image_embedding.cosine_distance(embedding).label("distance")
    rows = await session.execute(
        select(Product, distance)
        .where(
            Product.tenant_id == tenant_id,
            Product.is_active.is_(True),
            Product.image_embedding.is_not(None),
            Product.image_embedding.cosine_distance(embedding) <= max_distance,
        )
        .order_by(distance)
        .limit(limit)
    )
    return [SimilarProduct(product=row[0], similarity=1.0 - float(row[1])) for row in rows.all()]


async def _embed_product(
    product_id: uuid.UUID, image_url: str, embedder: ImageEmbedder, gate: asyncio.Semaphore
) -> tuple[uuid.UUID, str, list[float]] | None:
    async with gate:
        try:
            data = await fetch_bytes(image_url)
            await asyncio.to_thread(validate_image, data)
            return product_id, image_url, await embedder.embed_image(data)
        except (IntegrationError, InvalidImageError) as exc:
            logger.warning("Skipping image for product %s: %s", product_id, exc)
        except Exception:
            logger.exception("Unexpected failure embedding product %s", product_id)
    return None


async def _count_pending(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    return await session.scalar(
        select(func.count()).where(
            Product.tenant_id == tenant_id,
            Product.is_active.is_(True),
            Product.image_url.is_not(None),
            Product.image_embedding.is_(None),
        )
    ) or 0


async def index_pending_images(
    tenant_id: uuid.UUID,
    limit: int,
    embedder: ImageEmbedder,
    session_factory: SessionFactoryType = SessionFactory,
) -> IndexResult:
    """Embeds active products that have an image but no vector. Uses its own sessions."""
    limit = max(1, min(limit, MAX_INDEX_LIMIT))
    async with session_factory() as session:
        rows = (
            await session.execute(
                select(Product.id, Product.image_url)
                .where(
                    Product.tenant_id == tenant_id,
                    Product.is_active.is_(True),
                    Product.image_url.is_not(None),
                    Product.image_embedding.is_(None),
                )
                .order_by(Product.created_at)
                .limit(limit)
            )
        ).all()

    gate = asyncio.Semaphore(INDEX_CONCURRENCY)
    outcomes = await asyncio.gather(
        *(_embed_product(pid, url, embedder, gate) for pid, url in rows if url)
    )
    done = [o for o in outcomes if o is not None]

    async with session_factory() as session:
        for product_id, image_url, vector in done:
            # image_url guard: skip if the product's image changed while we were embedding.
            await session.execute(
                update(Product)
                .where(
                    Product.id == product_id,
                    Product.tenant_id == tenant_id,
                    Product.image_url == image_url,
                )
                .values(image_embedding=vector)
            )
        await session.commit()
        remaining = await _count_pending(session, tenant_id)
    return IndexResult(indexed=len(done), failed=len(rows) - len(done), remaining=remaining)


async def run_background_indexing(tenant_id: uuid.UUID, embedder: ImageEmbedder) -> None:
    """Entry point for BackgroundTasks: never raises."""
    try:
        await index_pending_images(tenant_id, DEFAULT_INDEX_LIMIT, embedder)
    except Exception:
        logger.exception("Background image indexing failed for tenant %s", tenant_id)


async def index_status(session: AsyncSession, tenant_id: uuid.UUID) -> IndexStatus:
    active = (Product.tenant_id == tenant_id, Product.is_active.is_(True))
    indexed = await session.scalar(
        select(func.count()).where(*active, Product.image_embedding.is_not(None))
    )
    no_image = await session.scalar(select(func.count()).where(*active, Product.image_url.is_(None)))
    return IndexStatus(
        indexed=indexed or 0,
        pending=await _count_pending(session, tenant_id),
        failed_or_without_image=no_image or 0,
    )
