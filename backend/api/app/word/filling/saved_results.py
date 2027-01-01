"""Says which Word fields Writer is to draw, and keeps the others' results."""

import re

from lxml import etree

from app.word import markup
from app.word.fields import field_marks
from app.word.rules import elements

# Writer draws these: page numbers, links, form boxes, and fields that set a
# value without showing it.
_DRAWN = frozenset(
    [
        "PAGE",
        "NUMPAGES",
        "HYPERLINK",
        "FORMCHECKBOX",
        "FORMDROPDOWN",
        "SET",
        "ASK",
    ]
)
# Without a saved result, Writer would show the time of the export.
_CLOCK = frozenset(["DATE", "TIME"])
_NAME = re.compile(r"\s*([A-Za-z]*)")


def _is_drawn(field: field_marks.Field) -> bool:
    found = _NAME.match(field.code)
    name = found.group(1).upper() if found else ""
    return name in _DRAWN or not (field.saved or name in _CLOCK)


def _drop(node: etree._Element) -> None:
    """Removes an element, and its run if only the run's settings are left."""
    around = markup.parent_of(node)
    around.remove(node)
    if around.tag in elements.RUNS and all(
        str(child.tag).endswith("}rPr") for child in around
    ):
        markup.parent_of(around).remove(around)


def _unwrap(simple: etree._Element) -> None:
    for child in list(simple):
        if child.tag not in elements.FIELD_DATA:
            simple.addprevious(child)
    markup.parent_of(simple).remove(simple)


def keep(root: etree._Element) -> bool:
    """Replaces fields with their saved results, except those Writer draws.

    A part whose fields cannot be told apart stays as it is.

    Returns:
        True if the part changed.
    """
    replaced = [
        field for field in field_marks.read(root) or [] if not _is_drawn(field)
    ]
    for field in replaced:
        if field.parts[0].tag == elements.SIMPLE_FIELD:
            _unwrap(field.parts[0])
            continue
        for node in field.parts:
            _drop(node)
    return bool(replaced)


def settled(root: etree._Element) -> bool:
    """Returns whether every field left shows the same in both exports."""
    fields = field_marks.read(root)
    return fields is not None and all(
        _is_drawn(field) and (field.saved or not field.nested)
        for field in fields
    )
