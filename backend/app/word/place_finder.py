"""Finds every place a value goes, in document order."""

from collections.abc import Iterator, Sequence
import dataclasses
import enum

from lxml import etree

from app import api_models
from app.word import controls
from app.word import markers
from app.word import markup
from app.word import names
from app.word import places

_P = f"{markup.WORD}p"
_T = f"{markup.WORD}t"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"
_PROPERTIES = (
    f"{markup.WORD}pPr",
    f"{markup.WORD}rPr",
    f"{markup.WORD}sdtPr",
    f"{markup.WORD}sdtEndPr",
)
# Elements whose content is not part of the document's text.
_IGNORED = frozenset(controls._REMOVED + _PROPERTIES)


class _Fixed(enum.IntEnum):
    """How much of the surrounding content the author fixed."""

    NOTHING = 0
    # A group fixes its text, while each control in it keeps its own lock.
    TEXT = 1
    EVERYTHING = 2


class _Walker:
    """Walks parts in document order, collecting marker text by paragraph."""

    def __init__(self) -> None:
        self._position = 0
        self._unnamed = 0

    def _paragraph(
        self, node: etree._Element, fixed: _Fixed
    ) -> Iterator[places.Place | places.Skipped]:
        runs: list[markers._Run] = []
        yield from self.walk(node, runs, fixed)
        yield from markers._markers(runs)

    def walk(
        self,
        node: etree._Element,
        runs: list[markers._Run],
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
            if tag == _P:
                yield from self._paragraph(child, fixed)
            elif tag == controls._SDT:
                yield from self._control(child, runs, fixed)
            elif (
                tag == _T
                or tag in markers._BREAKS
                or tag in markers._CHARACTERS
            ):
                text = markers._BREAKS.get(str(tag)) or markers._CHARACTERS.get(
                    str(tag)
                )
                text = text or child.text or ""
                # Each run keeps its element alive, so runs that cannot change
                # what is found are left out: empty ones and repeated breaks.
                if text and not (
                    tag in markers._BREAKS
                    and runs
                    and runs[-1].element.tag in markers._BREAKS
                ):
                    runs.append(
                        markers._Run(
                            self._position,
                            child,
                            text,
                            fixed is not _Fixed.NOTHING,
                        )
                    )
            else:
                yield from self.walk(child, runs, fixed)

    def _control(
        self, node: etree._Element, runs: list[markers._Run], fixed: _Fixed
    ) -> Iterator[places.Place | places.Skipped]:
        properties = node.find(f"{markup.WORD}sdtPr")
        content = node.find(f"{markup.WORD}sdtContent")
        if content is None or controls._deleted(content):
            return
        values: dict[str, str] = {}
        if properties is not None:
            values = {
                str(child.tag): controls._value(child) for child in properties
            }
        if f"{markup.WORD}group" in values:
            yield from self.walk(content, runs, max(fixed, _Fixed.TEXT))
            return
        locked = (
            fixed is _Fixed.EVERYTHING
            or values.get(f"{markup.WORD}lock", "") in controls._LOCKS
        )
        if any(tag in values for tag in controls._CONTAINERS):
            inner = _Fixed.EVERYTHING if locked else fixed
            yield from self.walk(content, runs, inner)
            return
        name, title = controls._names(values)
        label = title or names._label(name)
        rich = properties is None or not any(
            child.tag in controls._CONTROL_TYPES
            or child.tag in controls._UNSUPPORTED
            for child in properties
        )
        if (locked or rich) and controls._holds_fields(content):
            inner = _Fixed.EVERYTHING if locked else fixed
            yield from self.walk(content, runs, inner)
            return
        # A control separates the text on each side of it.
        runs.append(markers._Run(self._position, node, "\n", fixed=False))
        place = None
        if locked:
            yield places.Skipped(api_models.NoticeCode.LOCKED_CONTENT, label)
        elif any(tag in values for tag in controls._UNSUPPORTED) or (
            rich and not controls._plain(content)
        ):
            yield places.Skipped(
                api_models.NoticeCode.UNSUPPORTED_CONTROL, label
            )
        elif properties is not None:
            place = controls._control_place(node, properties, content)
        if place is None:
            return
        if (
            place.kind is places.Kind.CHOICE
            and not place.options
            and not place.allows_other
        ):
            yield places.Skipped(
                api_models.NoticeCode.UNSUPPORTED_CONTROL, label
            )
            return
        if not place.key:
            self._unnamed += 1
            place = dataclasses.replace(
                place,
                key=f"control:{self._unnamed}",
                label=f"{place.kind.value.title()} {self._unnamed}",
            )
        yield dataclasses.replace(place, position=self._position)


def locate(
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
        yield from walker.walk(part, [])
