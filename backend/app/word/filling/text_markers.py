"""Writes answers over `{{name}}` markers."""

from collections.abc import Sequence

from lxml import etree

from app.word import markup
from app.word import places
from app.word import run_text

_TEXT = f"{markup.WORD}t"
_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _kept(text: str) -> list[etree._Element]:
    """Holds text of the document that no marker covers.

    Returns:
        A text element, or nothing for no text.
    """
    if not text:
        return []
    element = etree.Element(_TEXT, {_SPACE: "preserve"})
    element.text = text
    return [element]


def _retype(
    element: etree._Element, edits: Sequence[tuple[int, int, str]]
) -> None:
    """Changes the text of a text element where it is.

    This takes far less memory and time than new elements, which answers need
    only for line breaks and tabs.
    """
    original = element.text or ""
    pieces: list[str] = []
    done = 0
    for start, end, text in edits:
        pieces += (original[done:start], run_text.clean(text))
        done = end
    pieces.append(original[done:])
    written = "".join(pieces)
    element.text = written
    if written != written.strip():
        element.set(_SPACE, "preserve")


def _rewrite(
    element: etree._Element, edits: Sequence[tuple[int, int, str]]
) -> None:
    """Replaces parts of the text of one element.

    Args:
        element: A text element, or a character that Word saves as an element.
        edits: The start, end and new text of each part, in order.
    """
    if element.tag == _TEXT and not any(
        "\n" in text or "\t" in text for _, _, text in edits
    ):
        _retype(element, edits)
        return
    # A character saved as an element is always covered as a whole.
    original = element.text or "" if element.tag == _TEXT else "-"
    written: list[etree._Element] = []
    done = 0
    for start, end, text in edits:
        written += _kept(original[done:start])
        written += run_text.elements(text)
        done = end
    written += _kept(original[done:])
    parent = element.getparent()
    assert parent is not None
    for new in written:
        element.addprevious(new)
    parent.remove(element)


class MarkerWriter:
    """Writes markers in the order they are found, an element at a time.

    Offsets count within an element's original text, so an element is
    rewritten once, after its last marker.
    """

    def __init__(self) -> None:
        """Starts with nothing to write."""
        self._element: etree._Element | None = None
        self._edits: list[tuple[int, int, str]] = []

    def write(self, slices: Sequence[places.Slice], text: str) -> None:
        """Takes the answer for one marker.

        The answer goes where the marker starts, so it takes the formatting of
        the first character.
        """
        for number, piece in enumerate(slices):
            if piece.element is not self._element:
                self.finish()
                self._element = piece.element
            self._edits.append(
                (piece.start, piece.end, text if number == 0 else "")
            )

    def finish(self) -> None:
        """Rewrites the element that is still waiting."""
        if self._element is not None:
            _rewrite(self._element, self._edits)
        self._element = None
        self._edits = []
