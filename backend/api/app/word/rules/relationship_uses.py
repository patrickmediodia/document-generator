"""Judges whether each element uses a relationship of the type it needs.

LibreOffice finds the part that an element names by the relationship's ID
alone, so the type says what a part is only if the element agrees.
"""

from collections.abc import Collection, Mapping

from lxml import etree

from app import errors
from app.word import markup
from app.word import refusals

_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_LINK = f"{_OFFICE}hyperlink"
_TEMPLATE = f"{_OFFICE}attachedTemplate"
# The only type that each of these elements can use, by local name.
_NEEDED = {
    "hyperlink": _LINK,
    "hlinkClick": _LINK,
    "hlinkHover": _LINK,
    "hlinkMouseOver": _LINK,
    "headerReference": f"{_OFFICE}header",
    "footerReference": f"{_OFFICE}footer",
}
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
    return kind != _LINK and (
        kind != _TEMPLATE or element == "attachedTemplate"
    )


def check(root: etree._Element, kinds: Mapping[str, Collection[str]]) -> None:
    """Refuses a part that uses a relationship as something it is not.

    Args:
        root: The part's root element.
        kinds: The types of the part's relationships, by their IDs.

    Raises:
        errors.RefusedError: An element needs another type.
    """
    if not kinds:
        return
    # A part can use one relationship a great many times.
    judged: set[tuple[str, str]] = set()
    for node in root.iter(etree.Element):
        for attribute, key in node.items():
            if str(attribute).startswith(_RELATIONSHIP_ATTRIBUTES):
                element = etree.QName(node).localname
                use = (element, str(key))
                if use not in judged:
                    types = kinds.get(use[1], ())
                    if not all(_fits(element, kind) for kind in types):
                        raise errors.RefusedError(*refusals.MISLABELLED)
                    judged.add(use)
