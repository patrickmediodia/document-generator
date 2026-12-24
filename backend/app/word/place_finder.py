"""Walks a document's parts to find every place a value goes."""

from collections.abc import Iterator, Sequence
import dataclasses
import enum

from lxml import etree

from app import api_models
from app.word import controls
from app.word import markers
from app.word import markup
from app.word import places

_PARAGRAPH = f"{markup.WORD}p"
_CONTROL = f"{markup.WORD}sdt"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"
_PROPERTIES = (
    f"{markup.WORD}pPr",
    f"{markup.WORD}rPr",
    f"{markup.WORD}sdtPr",
    f"{markup.WORD}sdtEndPr",
)
# Elements whose content is not part of the document's text.
_IGNORED = frozenset(controls.REMOVED + _PROPERTIES)


class _Fixed(enum.IntEnum):
    """How much of the surrounding content the author fixed."""

    NOTHING = 0
    # A group fixes its text, while each control in it keeps its own lock.
    TEXT = 1
    EVERYTHING = 2


class _Walker:
    """Walks parts in document order, counting elements and unnamed controls."""

    def __init__(self) -> None:
        self._position = 0
        self._unnamed = 0

    def _paragraph(
        self, node: etree._Element, fixed: _Fixed
    ) -> Iterator[places.Place | places.Skipped]:
        text = markers.ParagraphText()
        yield from self.walk(node, text, fixed)
        yield from text.markers()

    def walk(
        self,
        node: etree._Element,
        text: markers.ParagraphText,
        fixed: _Fixed = _Fixed.NOTHING,
    ) -> Iterator[places.Place | places.Skipped]:
        """Walks below a node, recording the text of its paragraph.

        Yields:
            The places and skipped items below the node.
        """
        two_forms: bool | None = None
        for child in node:
            tag = child.tag
            # Word saves some content, such as text boxes, in two forms. Only
            # the first is read, so that it counts once.
            if tag == _FALLBACK and two_forms is None:
                two_forms = node.find(_CHOICE) is not None
            if tag in _IGNORED or (tag == _FALLBACK and two_forms):
                continue
            self._position += 1
            if tag == _PARAGRAPH:
                yield from self._paragraph(child, fixed)
            elif tag == _CONTROL:
                yield from self._control(child, text, fixed)
            elif tag in markers.TEXT_ELEMENTS:
                text.add(
                    self._position, child, fixed=fixed is not _Fixed.NOTHING
                )
            else:
                yield from self.walk(child, text, fixed)

    def _control(
        self, node: etree._Element, text: markers.ParagraphText, fixed: _Fixed
    ) -> Iterator[places.Place | places.Skipped]:
        control = controls.read(node)
        if control is None:
            return
        if control.is_group:
            inner = max(fixed, _Fixed.TEXT)
            yield from self.walk(control.content, text, inner)
            return
        locked = fixed is _Fixed.EVERYTHING or control.is_locked
        looks_inside = control.is_wrapper or (
            (locked or control.is_rich) and control.holds_fields()
        )
        if looks_inside:
            inner = _Fixed.EVERYTHING if locked else fixed
            yield from self.walk(control.content, text, inner)
            return
        text.separate(self._position, node)
        if locked:
            code = api_models.NoticeCode.LOCKED_CONTENT
            yield places.Skipped(code, control.label)
        else:
            yield from self._place_of(control)

    def _place_of(
        self, control: controls.Control
    ) -> Iterator[places.Place | places.Skipped]:
        """Places what fills a control, numbering one that has no name.

        Yields:
            The place, or why there is none.
        """
        found = control.place()
        if isinstance(found, places.Place):
            if not found.key:
                self._unnamed += 1
                found = dataclasses.replace(
                    found,
                    key=f"control:{self._unnamed}",
                    label=f"{found.kind.value.title()} {self._unnamed}",
                )
            yield dataclasses.replace(found, position=self._position)
        elif found is not None:
            yield found


def find(
    parts: Sequence[etree._Element],
) -> Iterator[places.Place | places.Skipped]:
    """Yields every place a value goes.

    Args:
        parts: The roots of the parts that can hold fields.

    Yields:
        Each place. A paragraph's markers follow anything nested in it, so
        order places by their positions.
    """
    walker = _Walker()
    for part in parts:
        yield from walker.walk(part, markers.ParagraphText())
