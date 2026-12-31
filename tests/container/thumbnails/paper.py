"""Checks Letter paper and full-length edge marks against the Project brief."""

import math

from container_checks import failures

WIDTH, HEIGHT = 396, 512
_WHITE = bytes.fromhex("ffffff")
_YELLOW = bytes.fromhex("fff2cc")
# Project brief (#182 Change 12), adjacent to the white right and bottom edges.
_RIGHT = bytes.fromhex("fff8e3")
_BOTTOM = bytes.fromhex("fff6db")
_CORNER = bytes.fromhex("fffaeb")


def _spans(inset: int) -> tuple[range, ...]:
    """Returns the pixels covered by the four 160 to 196 pt Letter bars."""
    start = math.floor(160 * HEIGHT / 792)
    stop = math.ceil(196 * HEIGHT / 792)
    left = range(start * WIDTH, stop * WIDTH, WIDTH)
    top = range(start, stop)
    return (
        _shift(left, inset),
        _shift(left, WIDTH - 1 - inset),
        _shift(top, inset * WIDTH),
        _shift(top, (HEIGHT - 1 - inset) * WIDTH),
    )


def _shift(span: range, offset: int) -> range:
    """Returns a parallel span with the same length."""
    return range(span.start + offset, span.stop + offset, span.step)


# On both papers the largest RGB values in Writer and Poppler
# reach 89 inside a mark and 147 at its ends. Paper starts at 255.
_INK_LIMIT = 96
_END_LIMIT = 160


def _bars(rgb: list[bytes], *, png: bool) -> set[int]:
    """Returns the ink mask, allowing lighter antialiased endpoints."""
    ink: set[int] = set()
    left, right, top, bottom = _spans(0)
    for edge, inner in zip((left, right, top, bottom), _spans(1), strict=True):
        movable = png and edge in (right, bottom)
        mark = inner if movable and max(rgb[inner[1]]) < _INK_LIMIT else edge
        for i in mark:
            limit = _END_LIMIT if i in (mark[0], mark[-1]) else _INK_LIMIT
            failures.require(max(rgb[i]) < limit, "lost edge mark")
        ink.update(mark)
        if not png and edge in (left, right):
            ink.update(inner)
    return ink


def _check_png(rgb: list[bytes], color: bytes) -> None:
    """Checks every paper pixel including the two outer bands."""
    ink = _bars(rgb, png=True)
    for i, pixel in enumerate(rgb):
        if pixel == color or i in ink:
            continue
        y, x = divmod(i, WIDTH)
        if x == WIDTH - 1 or y == HEIGHT - 1:
            failures.require(pixel == _WHITE, "changed outer edge")
            continue
        right = x == WIDTH - 2 and rgb[i + 1] == _WHITE
        bottom = y == HEIGHT - 2 and rgb[i + WIDTH] == _WHITE
        blend = _CORNER if right and bottom else _RIGHT if right else _BOTTOM
        failures.require(
            color == _YELLOW and (right or bottom) and pixel == blend,
            f"changed paper at {x}, {y}",
        )


def _faults(rgb: list[bytes], color: bytes) -> None:
    """Confirms each damaged copy fails after the real PNG has passed."""
    bottom = _spans(0)[-1]
    if max(rgb[bottom[1]]) >= _INK_LIMIT:
        bottom = _spans(1)[-1]
    center = (HEIGHT // 2) * WIDTH + WIDTH // 2
    cases = [
        ("missing mark", bottom, color),
        ("short mark", bottom[:1], color),
        ("interior", range(center, center + 1), bytes(3)),
    ]
    if color == _YELLOW:
        # Keep injected strips clear of ink so only the paper check can fail.
        column = range(WIDTH - 2, 100 * WIDTH, WIDTH)
        row = range((HEIGHT - 2) * WIDTH, (HEIGHT - 2) * WIDTH + 100)
        cases.extend(
            [
                ("second white column", column, _WHITE),
                ("second white row", row, _WHITE),
                ("third column", _shift(column, -1), _RIGHT),
                ("third row", _shift(row, -WIDTH), _BOTTOM),
            ]
        )
    for name, indexes, value in cases:
        damaged = rgb.copy()
        for index in indexes:
            damaged[index] = value
        try:
            _check_png(damaged, color)
        except failures.CheckError as error:
            print("rejected", name, error)
            continue
        failures.require(False, f"accepted {name}")


def check(pdf: bytes, png: bytes, label: str) -> None:
    """Checks both full Letter images and exercises the negative controls."""
    color = _YELLOW if label == "paper" else _WHITE
    reference = [pdf[i : i + 3] for i in range(0, len(pdf), 3)]
    ink = _bars(reference, png=False)
    for i, pixel in enumerate(reference):
        if i in ink or pixel == color:
            continue
        failures.require(
            color == _YELLOW
            and i % WIDTH == WIDTH - 1
            and pixel == bytes.fromhex("fff7de"),
            "PDF paper changed",
        )
    image = [png[i : i + 3] for i in range(0, len(png), 3)]
    _check_png(image, color)
    _faults(image, color)
