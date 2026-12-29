"""Judges the relationships that tie a Word package's parts together.

The kinds are relationship types of ECMA-376 and of Microsoft's extensions to
it, as the Open XML SDK lists them.
"""

import posixpath
import re

from lxml import etree

from app import errors
from app.word import markup
from app.word import refusals
from app.word.rules import addresses

_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_HYPERLINK = f"{_OFFICE}hyperlink"
_TEMPLATE = f"{_OFFICE}attachedTemplate"
# Every program reads a name made of these alike.
_PLAIN_NAME = re.compile(r"[A-Za-z0-9_.-]+")
_EMBEDDED = ("/oleobject", "/control", "/activexcontrolbinary", "/afchunk")


def _all(start: str, names: str) -> frozenset[str]:
    return frozenset(start + name for name in names.split())


# A package among them is only a chart's workbook, which is checked on its own.
_OFFICE_KINDS = _all(
    _OFFICE,
    """
    officeDocument styles settings fontTable font theme themeOverride numbering
    webSettings header footer footnotes endnotes comments image chart
    chartUserShapes diagramData diagramLayout diagramQuickStyle diagramColors
    glossaryDocument customXml customXmlProps extended-properties
    custom-properties printerSettings package
    """,
)
_MICROSOFT_KINDS = _all(
    "http://schemas.microsoft.com/office/",
    """
    2007/relationships/customData
    2007/relationships/customDataProps
    2007/relationships/diagramDrawing
    2007/relationships/hdphoto
    2007/relationships/stylesWithEffects
    2011/relationships/chartColorStyle
    2011/relationships/chartStyle
    2011/relationships/commentsExtended
    2011/relationships/people
    2014/relationships/chartEx
    2016/09/relationships/commentsIds
    2018/08/relationships/commentsExtensible
    2019/05/relationships/documenttasks
    2020/02/relationships/classificationlabels
    2020/10/relationships/intelligence
    """,
)
_PACKAGE_KINDS = _all(
    "http://schemas.openxmlformats.org/package/2006/relationships/",
    """
    metadata/core-properties
    metadata/thumbnail
    digital-signature/origin
    digital-signature/signature
    digital-signature/certificate
    """,
)
# LibreOffice names the core properties so in its "Office Open XML Text".
_CORE_PROPERTIES = (
    "http://schemas.openxmlformats.org/officedocument/2006/relationships/"
    "metadata/core-properties"
)
_LISTED = (
    _OFFICE_KINDS
    | _MICROSOFT_KINDS
    | _PACKAGE_KINDS
    | {_HYPERLINK, _TEMPLATE, _CORE_PROPERTIES}
)


# The types whose parts are drawn as pictures.
PICTURE_KINDS = frozenset(
    (
        f"{_OFFICE}image",
        "http://schemas.microsoft.com/office/2007/relationships/hdphoto",
    )
)
# The listed types whose parts are not XML.
NOT_XML = (
    _all(_OFFICE, "image font printerSettings package hyperlink")
    | {_TEMPLATE}
    | _all(
        "http://schemas.openxmlformats.org/package/2006/relationships/",
        """
        metadata/thumbnail
        digital-signature/origin
        digital-signature/certificate
        """,
    )
    | _all(
        "http://schemas.microsoft.com/office/",
        "2007/relationships/hdphoto 2007/relationships/customData",
    )
)


def leads_to_xml(node: etree._Element) -> bool:
    """Tells whether a relationship's type means that its part is XML.

    Args:
        node: One Relationship element that is allowed.

    Returns:
        True if it does.
    """
    return node.get("Type", "") not in NOT_XML


def leads_to_picture(node: etree._Element) -> bool:
    """Tells whether a relationship's type means that its part is a picture.

    Args:
        node: One Relationship element that is allowed.

    Returns:
        True if it does.
    """
    return node.get("Type", "") in PICTURE_KINDS


def folder_depth(source: str) -> int:
    """Counts the folders that a part is in.

    Returns:
        The number of them.
    """
    folder = posixpath.dirname(source)
    return len(folder.split("/")) if folder else 0


def _is_plain(target: str, depth: int, *, xml: bool) -> bool:
    """Checks that a path to a part can be read in one way only.

    Programs differ on empty steps, "." and ".." among the names, backslashes,
    "#" and "?". They also differ on how a name is spelled, which matters for
    the parts that are XML, as only those are read.

    Args:
        target: The path, from the top if it starts with "/", otherwise from
            the folder of its source.
        depth: The folders that the source is in.
        xml: Whether the path leads to an XML part.

    Returns:
        True if it is written plainly.
    """
    if any(character in target for character in "\\?#"):
        return False
    above = depth
    steps = target.split("/")
    if target.startswith("/"):
        del steps[0]
        above = 0
    # ".." only leads, and never out of the package.
    ups = 0
    while ups < len(steps) and steps[ups] == "..":
        ups += 1
    names = steps[ups:]
    if ups > above or not names or any(n in ("", ".", "..") for n in names):
        return False
    # LibreOffice keeps the name _rels for relationships, and reads no part
    # through it.
    return not xml or all(
        _PLAIN_NAME.fullmatch(n) and n.lower() != "_rels" for n in names
    )


def _check_outside(kind: str, target: str) -> None:
    if kind == _HYPERLINK:
        if not addresses.is_allowed_link(target):
            raise errors.RefusedError(*refusals.LINK)
    elif kind == _TEMPLATE:
        if not addresses.is_local_template(target):
            raise errors.RefusedError(*refusals.REMOTE_TEMPLATE)
    else:
        raise errors.RefusedError(*refusals.LINKED_CONTENT)


def _check_inside(kind: str, target: str, depth: int) -> None:
    if kind not in _LISTED:
        raise errors.RefusedError(*refusals.EXTRA_PART)
    if kind == _HYPERLINK:
        # A relative address leads to a file beside the document.
        place = target.strip(" \t\r\n")
        if not place.startswith("#"):
            raise errors.RefusedError(*refusals.LINK)
    elif addresses.is_address(target):
        raise errors.RefusedError(*refusals.LINKED_CONTENT)
    elif not _is_plain(target, depth, xml=kind not in NOT_XML):
        raise errors.RefusedError(*refusals.MISLABELLED)


def check(node: etree._Element, depth: int) -> None:
    """Refuses a relationship that is not listed or reaches outside.

    Args:
        node: One Relationship element.
        depth: The folders that the part it belongs to is in.

    Raises:
        errors.RefusedError: The relationship is not allowed.
    """
    kind = node.get("Type", "")
    target = node.get("Target", "")
    if kind.lower().endswith("/vbaproject"):
        raise errors.RefusedError(*refusals.MACROS)
    if kind.lower().endswith(_EMBEDDED):
        raise errors.RefusedError(*refusals.EMBEDDED_OBJECT)
    if node.get("TargetMode", "").lower() == "external":
        _check_outside(kind, target)
    else:
        _check_inside(kind, target, depth)
