"""Shows each empty field of a preview as a shaded box with its name."""

import collections
from collections.abc import Callable, Iterator, Mapping, Sequence
import copy
import functools
import itertools

from lxml import etree

from app.word import markup
from app.word.fields import field_list
from app.word.fields import starts
from app.word.filling import content
from app.word.filling import emptying
from app.word.places import controls
from app.word.places import markers
from app.word.places import place_finder
from app.word.places import places
from app.word.values import run_text

_RUN = f"{markup.WORD}r"
_TEXT = f"{markup.WORD}t"
_PROPERTIES = f"{markup.WORD}rPr"
# Each box takes time here and in Writer, which both have a deadline.
_MOST = 5_000
# Properties longer than this, which no one writes by hand or with Word, would
# take too much memory to copy for each box.
_MOST_IN_PROPERTIES = 1_000
# Writer breaks the shade at U+00A0, but not at U+202F.
_NARROW_SPACE = "\u202f"
# A word joiner, which is not seen. Writer gives a whole link the look of its
# last run, so this one follows each box in the look of the text.
_JOINER = "\u2060"
_LOOK = {
    "color": {"val": "1B4470"},
    # An underline would hide the underscores of a name.
    "u": {"val": "none"},
    "shd": {"val": "clear", "color": "auto", "fill": "DCE9F8"},
    # Switched off, as a style can switch them on.
    "outline": {"val": "0"},
    "shadow": {"val": "0"},
    "emboss": {"val": "0"},
    "imprint": {"val": "0"},
}
# What would change the color of the box or of its text. A tracked change of
# format colors the text by its author.
_REPLACED = tuple(
    f"{markup.WORD}{name}" for name in (*_LOOK, "highlight", "rPrChange")
)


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
        The text that stays, and the run of each box with its joiner, in order.
    """
    text, hidden = run_text.shown(element)
    done = 0
    for start, end, name in edits:
        if kept := text[done : max(start - hidden, 0)]:
            yield run_text.text_element(kept)
        if name:
            yield _box(name, look)
            yield run_text.text_element(_JOINER)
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
    text_of: Callable[[etree._Element], str],
) -> None:
    """Notes what to replace for one `{{name}}`."""
    typed = "".join(text_of(s.element)[s.start : s.end] for s in place.slices)
    name = next(markers.read(typed)).name
    for piece in place.slices:
        edits[piece.element].append((piece.start, piece.end, name))
        name = ""


def _holds_only_a_name(held: etree._Element) -> bool:
    """Returns whether a control holds one `{{name}}` as text, and no more."""
    parts = [
        part
        for run in held.iter(_RUN)
        for part in run
        # Word notes in the run where a page last started.
        if part.tag not in (_PROPERTIES, f"{markup.WORD}lastRenderedPageBreak")
    ]
    if any(part.tag != _TEXT or len(part) for part in parts):
        return False
    text = "".join(part.text or "" for part in parts).strip()
    found = next(markers.read(text), None)
    return found is not None and found.match[0] == text


def _is_empty(place: places.Place) -> bool:
    """Returns whether the form's field starts empty here, and not by fault.

    A check box always shows a value.
    """
    if place.kind is places.Kind.CHECKBOX:
        return False
    if place.slices or starts.read(place) == starts.Start():
        return True
    held = markup.child_of(place.element, f"{markup.WORD}sdtContent")
    return _holds_only_a_name(held)


def _styled_by(place: places.Place) -> etree._Element:
    """Finds whose properties say how the box of a control looks.

    Returns:
        The first run that it holds, or else its settings.
    """
    held = markup.child_of(place.element, f"{markup.WORD}sdtContent")
    properties = markup.child_of(place.element, f"{markup.WORD}sdtPr")
    return next(held.iter(_RUN), properties)


def _is_short(owner: etree._Element) -> bool:
    """Returns whether its run properties are short enough to copy."""
    look = owner.find(_PROPERTIES)
    nodes = [] if look is None else look.iter()
    size = sum(1 + sum(map(len, node.attrib.values())) for node in nodes)
    return size <= _MOST_IN_PROPERTIES


def _is_hidden(run: etree._Element) -> bool:
    """Returns whether its own properties hide the run."""
    look = run.find(_PROPERTIES)
    if look is None:
        return False
    revealed = copy.deepcopy(look)
    content.reveal(revealed)
    return len(revealed) < len(look)


def _is_plain(place: places.Place) -> bool:
    """Returns whether a box there loses nothing and shows nothing more."""
    if not place.slices:
        held = markup.child_of(place.element, f"{markup.WORD}sdtContent")
        deleted = next(held.iter(*controls.REMOVED), None)
        return deleted is None and _is_short(_styled_by(place))
    runs = [markup.parent_of(piece.element) for piece in place.slices]
    return (
        # Not so in an equation.
        all(run.tag == _RUN and _is_short(run) for run in runs)
        # A comment or element in a text element would be lost.
        and not any(len(piece.element) for piece in place.slices)
        # The name and its braces are seen or hidden together.
        and len({_is_hidden(run) for run in runs}) == 1
    )


def replaces(place: places.Place) -> bool:
    """Returns whether the place shows as a box. The others stay as typed."""
    return _is_empty(place) and _is_plain(place)


def _replace_control(place: places.Place, label: str) -> None:
    """Puts one box where the content of a control was."""
    look = _styled_by(place).find(_PROPERTIES)
    box = _box(label, look)
    emptying.replace_content(place.element, box)
    joiner = run_text.text_element(_JOINER)
    box.addnext(content.run(copy.deepcopy(look), [joiner]))


def _form_labels(
    roots: Mapping[str, etree._Element], language: str | None
) -> dict[str, str]:
    """Reads what the form calls each field.

    Returns:
        The label of each field by its ID.
    """
    fields = field_list.scan(list(roots.values()), language).fields
    return {field.root.id: field.root.label for field in fields}


def draw(roots: Mapping[str, etree._Element], language: str | None) -> set[str]:
    """Puts a box wherever the form fills a place that holds no value.

    Args:
        roots: The root of each part by its name, of an upload that was checked.
        language: The default language of the document.

    Returns:
        The names of the parts that may have changed. None do if there would be
        too many boxes.
    """
    found = (
        place
        for place in place_finder.find(roots.values())
        if isinstance(place, places.Place) and replaces(place)
    )
    boxed = list(itertools.islice(found, _MOST + 1))
    if not boxed or len(boxed) > _MOST:
        return set()
    # A titled control shows its title. Another one shows what the form calls
    # its field, which can come from a title elsewhere.
    labels: dict[str, str] = {}
    if any(not place.slices and not place.titled for place in boxed):
        labels = _form_labels(roots, language)
    edits: dict[etree._Element, list[tuple[int, int, str]]]
    edits = collections.defaultdict(list)
    # Many names can share one text element, which is read once.
    text_of = functools.cache(markers.text_of)
    for place in boxed:
        if place.slices:
            _mark(place, edits, text_of)
        elif place.titled:
            _replace_control(place, place.label)
        else:
            # A key that only the second form of a text box has is not listed.
            _replace_control(place, labels.get(place.key, place.label))
    for run in dict.fromkeys(map(markup.parent_of, edits)):
        _rebuild(run, edits)
    return set(roots)
