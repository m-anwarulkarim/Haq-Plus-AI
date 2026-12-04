import asyncio
import io
import threading
from functools import lru_cache
from typing import Any, Protocol

import numpy as np
from PIL import Image

IMAGE_MODEL = "Qdrant/clip-ViT-B-32-vision"
TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
EMBEDDING_DIM = 512


class ImageEmbedder(Protocol):
    """Maps images and text into one shared 512-d, L2-normalised space (CLIP)."""

    async def embed_image(self, data: bytes) -> list[float]: ...

    async def embed_text(self, text: str) -> list[float]: ...


def _normalise(vector: Any) -> list[float]:
    array = np.asarray(vector, dtype=np.float64)
    norm = float(np.linalg.norm(array))
    if norm == 0.0:
        raise ValueError("Embedding has zero length")
    return (array / norm).tolist()


class FastEmbedClipEmbedder:
    """CLIP ViT-B/32 via fastembed (ONNX). Models download lazily on first use (~350 MB)."""

    def __init__(self) -> None:
        self._image_model: Any = None
        self._text_model: Any = None
        self._lock = threading.Lock()

    def _load_image_model(self) -> Any:
        with self._lock:
            if self._image_model is None:
                from fastembed import ImageEmbedding

                self._image_model = ImageEmbedding(IMAGE_MODEL)
            return self._image_model

    def _load_text_model(self) -> Any:
        with self._lock:
            if self._text_model is None:
                from fastembed import TextEmbedding

                self._text_model = TextEmbedding(TEXT_MODEL)
            return self._text_model

    def _embed_image_sync(self, data: bytes) -> list[float]:
        with Image.open(io.BytesIO(data)) as decoded:
            rgb = decoded.convert("RGB")
        return _normalise(next(iter(self._load_image_model().embed([rgb]))))

    def _embed_text_sync(self, text: str) -> list[float]:
        return _normalise(next(iter(self._load_text_model().embed([text]))))

    async def embed_image(self, data: bytes) -> list[float]:
        return await asyncio.to_thread(self._embed_image_sync, data)

    async def embed_text(self, text: str) -> list[float]:
        return await asyncio.to_thread(self._embed_text_sync, text)


@lru_cache
def _shared_embedder() -> FastEmbedClipEmbedder:
    return FastEmbedClipEmbedder()


def get_image_embedder() -> ImageEmbedder:
    """FastAPI dependency; tests override it with a deterministic fake."""
    return _shared_embedder()
