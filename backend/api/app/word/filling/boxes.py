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
_PROPERTIES = f"{markup.WORD}rPr"
_MOST_BOXES_IN_TIME = 5_000
_LONGEST_COPIED_PROPERTIES = 10_000
_UNBROKEN_SHADE_SPACE = "\u202f"
# Writer gives a whole link the look of its last run. U+2060 moves line breaks.
_LINK_LOOK_MARK = "\u200e"
_SHOWS_UNDERSCORES = {"val": "none"}
_OFF_EVEN_IF_STYLED = ("outline", "shadow", "emboss", "imprint")
_LOOK = {
    "color": {"val": "1B4470"},
    "u": _SHOWS_UNDERSCORES,
    "shd": {"val": "clear", "color": "auto", "fill": "DCE9F8"},
    **{tag: {"val": "0"} for tag in _OFF_EVEN_IF_STYLED},
}
_RECOLORS_TEXT = ("highlight", "rPrChange")
_REPLACED = tuple(f"{markup.WORD}{name}" for name in (*_LOOK, *_RECOLORS_TEXT))


def _recolors(look: etree._Element) -> bool:
    """Returns whether a run property would change the colors of a box."""
    tag = str(look.tag)
    return tag in _REPLACED or tag.startswith(markup.WORD_2010)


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
        if _recolors(child):
            look.remove(child)
    for tag, values in _LOOK.items():
        attributes = {
            f"{markup.WORD}{key}": value for key, value in values.items()
        }
        etree.SubElement(look, f"{markup.WORD}{tag}", attributes)
    padded = f"{_UNBROKEN_SHADE_SPACE}{name}{_UNBROKEN_SHADE_SPACE}"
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
        The text that stays, and the run of each box with its mark, in order.
    """
    text, hidden = run_text.shown(element)
    done = 0
    for start, end, name in edits:
        if kept := text[done : max(start - hidden, 0)]:
            yield run_text.text_element(kept)
        if name:
            yield _box(name, look)
            yield run_text.text_element(_LINK_LOOK_MARK)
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
    """Returns whether a control shows one `{{name}}` and no other text."""
    text = (starts.shown_text(held) or "").strip(" ")
    found = next(markers.read(text), None)
    return found is not None and found.match[0] == text


def _is_empty(place: places.Place) -> bool:
    """Returns whether the form's field holds no value here.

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
    return (
        look is None or len(etree.tostring(look)) <= _LONGEST_COPIED_PROPERTIES
    )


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
    outside_equations = all(run.tag == _RUN for run in runs)
    nothing_inside_text = not any(len(piece.element) for piece in place.slices)
    seen_or_hidden_as_one = len({_is_hidden(run) for run in runs}) == 1
    return (
        outside_equations
        and nothing_inside_text
        and seen_or_hidden_as_one
        and all(map(_is_short, runs))
    )


def replaces(place: places.Place) -> bool:
    """Returns whether the place shows as a box. The others stay as typed."""
    return _is_empty(place) and _is_plain(place)


def _replace_control(place: places.Place, label: str) -> None:
    """Puts one box where the content of a control was."""
    look = _styled_by(place).find(_PROPERTIES)
    box = _box(label, look)
    emptying.replace_content(place.element, box)
    mark = run_text.text_element(_LINK_LOOK_MARK)
    box.addnext(content.run(copy.deepcopy(look), [mark]))


def _labels_for_untitled(
    boxed: Sequence[places.Place],
    roots: Mapping[str, etree._Element],
    language: str | None,
) -> dict[str, str]:
    """Reads what the form calls each field, if a control has no title.

    Returns:
        The label of each field by its ID, or none if no control needs one.
    """
    if all(place.slices or place.titled for place in boxed):
        return {}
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
    boxed = list(itertools.islice(found, _MOST_BOXES_IN_TIME + 1))
    if not boxed or len(boxed) > _MOST_BOXES_IN_TIME:
        return set()
    form_labels = _labels_for_untitled(boxed, roots, language)
    edits: dict[etree._Element, list[tuple[int, int, str]]]
    edits = collections.defaultdict(list)
    read_once = functools.cache(markers.text_of)
    for place in boxed:
        if place.slices:
            _mark(place, edits, read_once)
        else:
            form_label = None if place.titled else form_labels.get(place.key)
            _replace_control(place, form_label or place.label)
    for run in dict.fromkeys(map(markup.parent_of, edits)):
        _rebuild(run, edits)
    return set(roots)
