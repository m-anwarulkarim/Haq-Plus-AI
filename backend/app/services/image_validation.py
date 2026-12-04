import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
MAX_IMAGE_PIXELS = 25_000_000
MAX_IMAGE_SIDE = 8_000

# Defence in depth: Pillow itself refuses to decode far beyond this limit.
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


class InvalidImageError(ValueError):
    """The bytes are not an acceptable image. `kind` tells callers how to map it."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class ImageInfo:
    format: str
    width: int
    height: int


def validate_image(data: bytes) -> ImageInfo:
    """Fully decodes the bytes and checks the real format and size (never trusts headers)."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            image_format = image.format or ""
            width, height = image.size
            if image_format not in ALLOWED_FORMATS:
                raise InvalidImageError("unsupported_format", "Only JPEG, PNG and WEBP are allowed")
            if max(width, height) > MAX_IMAGE_SIDE or width * height > MAX_IMAGE_PIXELS:
                raise InvalidImageError("too_large_dimensions", "Image dimensions are too large")
            image.load()
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise InvalidImageError("corrupt", "File is not a valid image") from exc
    return ImageInfo(format=image_format, width=width, height=height)
