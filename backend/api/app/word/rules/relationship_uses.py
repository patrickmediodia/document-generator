"""Judges whether each element uses a relationship of the type it needs.

LibreOffice finds the part that an element names by the relationship's ID
alone, so the type says what a part is only if the element agrees.
"""

from collections.abc import Collection, Mapping, Sequence

from lxml import etree

from app import errors
from app.word import markup
from app.word import refusals
from app.word.rules import relationships

_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_LINK = f"{_OFFICE}hyperlink"
_TEMPLATE = f"{_OFFICE}attachedTemplate"
# The only type that each of these elements can use, by local name.
_NEEDED = {
    "hyperlink": _LINK,
    "hlinkClick": _LINK,
    "hlinkHover": _LINK,
    "hlinkMouseOver": _LINK,
    "picAttrSrcUrl": _LINK,
    "headerReference": f"{_OFFICE}header",
    "footerReference": f"{_OFFICE}footer",
}
# No rule reads the parts of these types, so only the elements made for them
# can use them.
_UNREAD = (
    relationships.NOT_XML - relationships.PICTURE_KINDS - {_LINK, _TEMPLATE}
)
_MADE_FOR = {
    f"{_OFFICE}font": (
        "embedRegular",
        "embedBold",
        "embedItalic",
        "embedBoldItalic",
    ),
    f"{_OFFICE}package": ("externalData",),
    f"{_OFFICE}printerSettings": ("printerSettings",),
}
_DIAGRAM_DRAWING = "relId"
# How the attributes that name a relationship start.
_RELATIONSHIP_ATTRIBUTES = (
    f"{{{markup.OFFICE_RELATIONSHIPS}}}",
    "{http://purl.oclc.org/ooxml/officeDocument/relationships}",
    f"{markup.OFFICE_VML}relid",
)


def _fits(element: str, kind: str) -> bool:
    """Tells whether an element can use a relationship of a type.

    Args:
        element: The element's local name.
        kind: The relationship's type.

    Returns:
        True if it can. A type that reaches outside the file is only for its
        own element.
    """
    needed = _NEEDED.get(element)
    if needed is not None:
        return kind == needed
    if kind in _UNREAD:
        return element in _MADE_FOR.get(kind, ())
    return kind != _LINK and (
        kind != _TEMPLATE or element == "attachedTemplate"
    )


def _judge(element: str, kinds: Collection[str]) -> None:
    """Refuses an element that cannot use each of these types.

    Raises:
        errors.RefusedError: It needs another type.
    """
    if not all(_fits(element, kind) for kind in kinds):
        raise errors.RefusedError(*refusals.MISLABELLED)


def _uses(root: etree._Element) -> tuple[set[tuple[str, str]], set[str]]:
    """Finds the relationships that a part names, each once.

    Returns:
        Each element with the ID it names, and the IDs that name the drawings
        of diagrams.
    """
    named: set[tuple[str, str]] = set()
    drawings: set[str] = set()
    for node in root.iter(etree.Element):
        for attribute, key in node.items():
            if attribute == _DIAGRAM_DRAWING:
                drawings.add(str(key))
            elif str(attribute).startswith(_RELATIONSHIP_ATTRIBUTES):
                named.add((etree.QName(node).localname, str(key)))
    return named, drawings


def check(
    root: etree._Element,
    own: Mapping[str, Collection[str]],
    linked_from: Sequence[Mapping[str, Collection[str]]],
) -> None:
    """Refuses a part that uses a relationship as something it is not.

    A diagram's data names the diagram's drawing by an ID that belongs to the
    part that shows the diagram.

    Args:
        root: The part's root element.
        own: The types of the part's relationships, by their IDs.
        linked_from: The same for each part that links to this one.

    Raises:
        errors.RefusedError: An element needs another type.
    """
    if not own and not linked_from:
        return
    named, drawings = _uses(root)
    for element, key in named:
        _judge(element, own.get(key, ()))
    for kinds in linked_from:
        for key in kinds.keys() & drawings:
            _judge(_DIAGRAM_DRAWING, kinds[key])
