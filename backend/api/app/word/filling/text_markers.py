"""Writes answers over `{{name}}` markers."""

from collections.abc import Sequence

from lxml import etree

from app.word import markup
from app.word.fields import places
from app.word.values import run_text

_TEXT = f"{markup.WORD}t"


def _kept(text: str) -> list[etree._Element]:
    """Holds text of the document that no marker covers.

    Returns:
        A text element, or nothing for no text.
    """
    return [run_text.text_element(text)] if text else []


def _shown(
    element: etree._Element, edits: Sequence[tuple[int, int, str]]
) -> tuple[str, list[tuple[int, int, str]]]:
    """Leaves out the spaces that Word does not show, so they stay unseen.

    Returns:
        The text, and the parts to replace, counted within it.
    """
    text, hidden = run_text.shown(element)
    moved = [
        (
            min(max(start - hidden, 0), len(text)),
            min(max(end - hidden, 0), len(text)),
            new,
        )
        for start, end, new in edits
    ]
    return text, moved


def _edit_in_place(
    element: etree._Element, edits: Sequence[tuple[int, int, str]]
) -> None:
    """Changes the text of a text element where it is.

    This takes far less memory and time than new elements, which answers need
    only for line breaks and tabs.
    """
    original, moved = _shown(element, edits)
    pieces: list[str] = []
    done = 0
    for start, end, text in moved:
        pieces += (original[done:start], run_text.clean(text))
        done = end
    pieces.append(original[done:])
    run_text.retype(element, "".join(pieces))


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
        _edit_in_place(element, edits)
        return
    # A character saved as an element is always covered as a whole.
    original, moved = "-", list(edits)
    if element.tag == _TEXT:
        original, moved = _shown(element, edits)
    written: list[etree._Element] = []
    done = 0
    for start, end, text in moved:
        written += _kept(original[done:start])
        written += run_text.elements(text)
        done = end
    written += _kept(original[done:])
    parent = markup.parent_of(element)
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
