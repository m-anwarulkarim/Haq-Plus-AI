import io
import math

from PIL import Image

from app.integrations.image_embedder import EMBEDDING_DIM

COLOURS = {"red": (220, 30, 30), "blue": (30, 40, 220), "green": (30, 200, 40)}


def make_image(colour: tuple[int, int, int], fmt: str = "PNG", size: tuple[int, int] = (32, 32)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, format=fmt)
    return buffer.getvalue()


def _unit(rgb: tuple[float, float, float]) -> list[float]:
    values = [*((c - 128.0) / 128.0 for c in rgb), 0.05]
    norm = math.sqrt(sum(v * v for v in values))
    return [v / norm for v in values] + [0.0] * (EMBEDDING_DIM - len(values))


class ColourEmbedder:
    """Deterministic stand-in for CLIP: the vector is the image's mean colour."""

    def __init__(self) -> None:
        self.image_calls = 0

    async def embed_image(self, data: bytes) -> list[float]:
        self.image_calls += 1
        with Image.open(io.BytesIO(data)) as image:
            pixel = image.convert("RGB").resize((1, 1)).getpixel((0, 0))
        return _unit(tuple(float(c) for c in pixel))  # type: ignore[arg-type]

    async def embed_text(self, text: str) -> list[float]:
        for name, rgb in COLOURS.items():
            if name in text.lower():
                return _unit(tuple(float(c) for c in rgb))
        return _unit((1.0, 1.0, 1.0))
