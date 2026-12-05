"""WCAG 2.x contrast of white text on a brand colour (advisory only, never blocks saving)."""

MIN_TEXT_CONTRAST = 4.5


def _linear(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue)


def contrast_with_white(color: str) -> float:
    return 1.05 / (relative_luminance(color) + 0.05)


def warnings_for(primary: str | None, accent: str | None) -> list[str]:
    """Warnings for the colours given; pass None to skip one (e.g. an untouched default)."""
    found = []
    for label, color in (("Primary", primary), ("Accent", accent)):
        if color is None:
            continue
        ratio = contrast_with_white(color)
        if ratio < MIN_TEXT_CONTRAST:
            found.append(
                f"{label} colour is too light for white text "
                f"(contrast {ratio:.1f}:1, need {MIN_TEXT_CONTRAST}:1)"
            )
    return found
