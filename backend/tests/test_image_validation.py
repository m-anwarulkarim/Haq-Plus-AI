import pytest
from PIL import Image

from app.services import image_validation
from app.services.image_validation import InvalidImageError, validate_image
from tests.fake_embedder import COLOURS, make_image


@pytest.mark.parametrize(("fmt", "expected"), [("PNG", "PNG"), ("JPEG", "JPEG"), ("WEBP", "WEBP")])
def test_accepts_allowed_formats(fmt: str, expected: str) -> None:
    info = validate_image(make_image(COLOURS["red"], fmt))

    assert info.format == expected and (info.width, info.height) == (32, 32)


@pytest.mark.parametrize("fmt", ["GIF", "BMP"])
def test_rejects_other_formats(fmt: str) -> None:
    with pytest.raises(InvalidImageError) as error:
        validate_image(make_image(COLOURS["red"], fmt))

    assert error.value.kind == "unsupported_format"


def test_rejects_corrupt_and_truncated_bytes() -> None:
    good = make_image(COLOURS["red"], "PNG", (200, 200))

    for bad in (b"not an image", b"", good[: len(good) // 2]):
        with pytest.raises(InvalidImageError) as error:
            validate_image(bad)
        assert error.value.kind == "corrupt"


def test_rejects_oversized_dimensions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_validation, "MAX_IMAGE_SIDE", 16)

    with pytest.raises(InvalidImageError) as error:
        validate_image(make_image(COLOURS["red"]))

    assert error.value.kind == "too_large_dimensions"


def test_rejects_too_many_pixels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_validation, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(InvalidImageError) as error:
        validate_image(make_image(COLOURS["red"], size=(20, 20)))

    assert error.value.kind == "too_large_dimensions"


def test_decompression_bomb_is_reported_as_corrupt(monkeypatch: pytest.MonkeyPatch) -> None:
    data = make_image(COLOURS["red"], size=(64, 64))
    monkeypatch.setattr(image_validation, "MAX_IMAGE_PIXELS", 10_000_000)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10)

    with pytest.raises(InvalidImageError):
        validate_image(data)
