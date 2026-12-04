"""Download the embedding models before the first customer needs them.

Models are fetched lazily on first use. On a fresh server that first fetch (~600 MB) used to
happen inside a customer's chat request, which then waited, holding the model lock, until the
download finished. Warming at startup (and during deploy) moves that cost out of the request path.
"""

import logging

logger = logging.getLogger(__name__)


def warm_models() -> None:
    """Blocking: instantiate every model once so its files land in the cache directory."""
    from fastembed import ImageEmbedding, TextEmbedding

    from app.agents.embeddings import TEXT_MODEL as MEMORY_TEXT_MODEL
    from app.integrations.image_embedder import IMAGE_MODEL
    from app.integrations.image_embedder import TEXT_MODEL as CLIP_TEXT_MODEL

    TextEmbedding(MEMORY_TEXT_MODEL)
    TextEmbedding(CLIP_TEXT_MODEL)
    ImageEmbedding(IMAGE_MODEL)


def warm_models_quietly() -> None:
    """Startup variant: never raises, so a flaky network cannot stop the API from serving."""
    try:
        warm_models()
        logger.info("Embedding models are cached and ready")
    except Exception:
        logger.exception("Embedding model warm-up failed; models will load on first use")
