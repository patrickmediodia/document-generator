"""Finds `{{name}}` in the text of one paragraph."""

import bisect
from collections.abc import Iterator
import dataclasses
import functools
import itertools
import re
from typing import NamedTuple

from lxml import etree

from app import shared_models
from app.word import markup
from app.word.places import names
from app.word.places import places

_MARKER = re.compile(r"(?<!\{)\{\{([^{}\t\n]*)\}\}(?!\})")
# Text that a marker's name cannot contain.
_BREAKS = {
    f"{markup.WORD}tab": "\t",
    f"{markup.WORD}br": "\n",
    f"{markup.WORD}cr": "\n",
}
# Characters that Word saves as elements and a name can contain.
_CHARACTERS = {f"{markup.WORD}noBreakHyphen": "-"}
TEXT_ELEMENTS = frozenset([f"{markup.WORD}t", *_BREAKS, *_CHARACTERS])


@dataclasses.dataclass(frozen=True, slots=True)
class _Run:
    """A piece of a paragraph's text."""

    position: int
    element: etree._Element
    text: str
    fixed: bool


_EXCERPT_LENGTH = 60


def _malformed(rest: list[str]) -> Iterator[places.Skipped]:
    """Reports braces that are left once the markers are taken out.

    Yields:
        The text around the first of them.
    """
    # A separator keeps braces on both sides of a marker apart.
    left = "\x00".join(rest)
    found = [index for mark in ("{{", "}}") if (index := left.find(mark)) >= 0]
    if found:
        start = max(0, min(found) - 20)
        yield places.Skipped(
            shared_models.NoticeCode.MALFORMED_MARKER,
            left[start : start + _EXCERPT_LENGTH].replace("\x00", " "),
        )


# A document can repeat one marker hundreds of thousands of times.
@functools.lru_cache(maxsize=1024)
def _named(text: str) -> tuple[str, str, str]:
    """Reads a marker's name once for each way it is written.

    Returns:
        The name, its key and its label.
    """
    name = names.read(text)
    return name, names.key(name), names.label(name)


class Marker(NamedTuple):
    """One `{{name}}` in a piece of text."""

    match: re.Match[str]
    name: str
    key: str
    label: str


def read(text: str) -> Iterator[Marker]:
    """Finds the markers in text, which have something to match by.

    Yields:
        Each marker, in order.
    """
    for match in _MARKER.finditer(text):
        name, key, label = _named(match[1])
        if key:
            yield Marker(match, name, key, label)


def text_of(node: etree._Element) -> str:
    """Reads the text of one of `TEXT_ELEMENTS`, or of one of its kind.

    Returns:
        The text, with the character that stands for a break or a hyphen.
    """
    tag = str(node.tag)
    return _BREAKS.get(tag) or _CHARACTERS.get(tag) or node.text or ""


class ParagraphText:
    """Collects the text of one paragraph, then finds the markers in it."""

    def __init__(self) -> None:
        """Starts with no text."""
        self._runs: list[_Run] = []

    def add(self, position: int, node: etree._Element, *, fixed: bool) -> None:
        """Adds the text of one of `TEXT_ELEMENTS`."""
        tag = str(node.tag)
        text = text_of(node)
        # Each run keeps its element alive, so runs that cannot change what is
        # found are left out: empty ones and repeated breaks.
        repeated_break = (
            tag in _BREAKS
            and self._runs
            and self._runs[-1].element.tag in _BREAKS
        )
        if text and not repeated_break:
            self._runs.append(_Run(position, node, text, fixed))

    def separate(self, position: int, control: etree._Element) -> None:
        """Keeps the text on each side of a control apart."""
        self._runs.append(_Run(position, control, "\n", fixed=False))

    def _slices(
        self, span: tuple[int, int], starts: list[int], covered: range
    ) -> tuple[places.Slice, ...]:
        """Turns a span of the joined text into parts of elements.

        Args:
            span: Where the span starts and ends in the joined text.
            starts: Where each run starts in the joined text.
            covered: The runs that the span touches.

        Returns:
            The part of each run's element, counted within its own text.
        """
        start, end = span
        return tuple(
            places.Slice(
                self._runs[index].element,
                max(start - starts[index], 0),
                min(end, starts[index + 1]) - starts[index],
            )
            for index in covered
        )

    def markers(self) -> Iterator[places.Place | places.Skipped]:
        """Finds the markers.

        Yields:
            Each marker, then the first braces that are not part of one.
        """
        joined = "".join(run.text for run in self._runs)
        # Most paragraphs have neither, and need no more work.
        if "{{" not in joined and "}}" not in joined:
            return
        lengths = (len(run.text) for run in self._runs)
        starts = list(itertools.accumulate(lengths, initial=0))
        rest: list[str] = []
        end = 0
        for match, name, key, label in read(joined):
            rest.append(joined[end : match.start()])
            end = match.end()
            first = bisect.bisect_right(starts, match.start()) - 1
            last = bisect.bisect_left(starts, match.end())
            if any(run.fixed for run in self._runs[first:last]):
                yield places.Skipped(
                    shared_models.NoticeCode.LOCKED_CONTENT, name
                )
                continue
            yield places.Place(
                key=f"name:{key}",
                kind=places.Kind.TEXT,
                label=label,
                element=self._runs[first].element,
                slices=self._slices(match.span(), starts, range(first, last)),
                position=self._runs[first].position,
            )
        rest.append(joined[end:])
        yield from _malformed(rest)
