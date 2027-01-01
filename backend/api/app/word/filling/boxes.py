"""Shows each empty field of a preview as a shaded box with its name."""

import collections
from collections.abc import Iterator, Mapping, Sequence
import copy
import itertools

from lxml import etree

from app.word import markup
from app.word.fields import starts
from app.word.filling import content
from app.word.filling import emptying
from app.word.places import markers
from app.word.places import place_finder
from app.word.places import places
from app.word.values import run_text

_RUN = f"{markup.WORD}r"
_PROPERTIES = f"{markup.WORD}rPr"
# Each box takes time here and in Writer, which both have a deadline.
_MOST = 5_000
# Shaded with the name. Writer parts the shade at U+00A0, but not at this one.
_NARROW_SPACE = "\u202f"
_LOOK = {
    "color": {"val": "1B4470"},
    # An underline would hide the underscores of a name.
    "u": {"val": "none"},
    "shd": {"val": "clear", "color": "auto", "fill": "DCE9F8"},
}
# What would change the color of the box or of its text.
_REPLACED = tuple(f"{markup.WORD}{name}" for name in (*_LOOK, "highlight"))


def _box(name: str, around: etree._Element | None) -> etree._Element:
    """Builds the run of one box.

    Args:
        name: What it shows.
        around: The run properties of the text that it replaces.

    Returns:
        The run, which looks like that text but for its colors.
    """
    look = (
        etree.Element(_PROPERTIES) if around is None else copy.deepcopy(around)
    )
    for child in list(look):
        # Word 2010 added text effects, such as a gradient, over the color.
        if child.tag in _REPLACED or str(child.tag).startswith(
            markup.WORD_2010
        ):
            look.remove(child)
    for tag, values in _LOOK.items():
        attributes = {
            f"{markup.WORD}{key}": value for key, value in values.items()
        }
        etree.SubElement(look, f"{markup.WORD}{tag}", attributes)
    padded = f"{_NARROW_SPACE}{name}{_NARROW_SPACE}"
    return content.run(look, [run_text.text_element(padded)])


def _parted(
    element: etree._Element,
    edits: Sequence[tuple[int, int, str]],
    look: etree._Element | None,
) -> Iterator[etree._Element]:
    """Parts a text element around its boxes.

    Args:
        element: A text element, or a character saved as an element.
        edits: The start, end and name of each part to replace, in order. A
            part that continues a name from an earlier element has none.
        look: The run properties of the element.

    Yields:
        The text that stays and the run of each box, in order.
    """
    text, hidden = run_text.shown(element)
    done = 0
    for start, end, name in edits:
        if kept := text[done : max(start - hidden, 0)]:
            yield run_text.text_element(kept)
        if name:
            yield _box(name, look)
        done = max(end - hidden, 0)
    if kept := text[done:]:
        yield run_text.text_element(kept)


def _rebuild(
    run: etree._Element,
    edits: Mapping[etree._Element, Sequence[tuple[int, int, str]]],
) -> None:
    """Replaces a run with its boxes, and runs of what is between them."""
    look = run.find(_PROPERTIES)
    between: etree._Element | None = None
    for child in list(run):
        if child is look:
            continue
        pieces = (
            _parted(child, edits[child], look) if child in edits else [child]
        )
        for piece in pieces:
            if piece.tag == _RUN:
                run.addprevious(piece)
                between = None
                continue
            if between is None:
                between = content.run(copy.deepcopy(look), [])
                run.addprevious(between)
            between.append(piece)
    markup.parent_of(run).remove(run)


def _mark(
    place: places.Place,
    edits: dict[etree._Element, list[tuple[int, int, str]]],
) -> None:
    """Notes what to replace for one `{{name}}`.

    One with a part in no ordinary run, as in an equation, stays as typed.
    """
    if any(markup.parent_of(s.element).tag != _RUN for s in place.slices):
        return
    typed = "".join(
        markers.text_of(s.element)[s.start : s.end] for s in place.slices
    )
    name = next(markers.read(typed)).name
    for piece in place.slices:
        edits[piece.element].append((piece.start, piece.end, name))
        name = ""


def _is_empty(place: places.Place) -> bool:
    """Returns whether it shows no value. A check box always shows one."""
    return (
        place.kind is not places.Kind.CHECKBOX
        and starts.read(place) == starts.Start()
    )


def _replace_control(place: places.Place) -> None:
    """Puts one box where the content of a control was."""
    properties = markup.child_of(place.element, f"{markup.WORD}sdtPr")
    held = markup.child_of(place.element, f"{markup.WORD}sdtContent")
    # A control without a run says in its own settings how its text looks.
    first = next(held.iter(_RUN), properties)
    box = _box(place.label, first.find(_PROPERTIES))
    emptying.replace_content(place.element, box)


def draw(roots: Mapping[str, etree._Element]) -> set[str]:
    """Puts a box wherever the form fills a place that holds no value.

    Args:
        roots: The root of each part by its name.

    Returns:
        The names of the parts that may have changed. None do if there would be
        too many boxes.
    """
    found = (
        place
        for place in place_finder.find(roots.values())
        if isinstance(place, places.Place) and _is_empty(place)
    )
    boxed = list(itertools.islice(found, _MOST + 1))
    if not boxed or len(boxed) > _MOST:
        return set()
    edits: dict[etree._Element, list[tuple[int, int, str]]]
    edits = collections.defaultdict(list)
    for place in boxed:
        if place.slices:
            _mark(place, edits)
        else:
            _replace_control(place)
    for run in dict.fromkeys(map(markup.parent_of, edits)):
        _rebuild(run, edits)
    return set(roots)
