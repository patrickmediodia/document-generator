"""Judges the relationships that tie a Word package's parts together.

The kinds are relationship types of ECMA-376 and of Microsoft's extensions to
it, as the Open XML SDK lists them.
"""

from lxml import etree

from app import errors
from app.word import markup
from app.word import refusals
from app.word.rules import addresses

_OFFICE = f"{markup.OFFICE_RELATIONSHIPS}/"
_HYPERLINK = f"{_OFFICE}hyperlink"
_TEMPLATE = f"{_OFFICE}attachedTemplate"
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


# The listed types whose parts are not XML.
_NOT_XML = (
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
    return node.get("Type", "") not in _NOT_XML


def _check_outside(kind: str, target: str) -> None:
    if kind == _HYPERLINK:
        if not addresses.is_allowed_link(target):
            raise errors.RefusedError(*refusals.LINK)
    elif kind == _TEMPLATE:
        if not addresses.is_local_template(target):
            raise errors.RefusedError(*refusals.REMOTE_TEMPLATE)
    else:
        raise errors.RefusedError(*refusals.LINKED_CONTENT)


def _check_inside(kind: str, target: str) -> None:
    if kind not in _LISTED:
        raise errors.RefusedError(*refusals.EXTRA_PART)
    if kind == _HYPERLINK:
        # A relative address leads to a file beside the document.
        place = target.strip()
        if place and not place.startswith("#"):
            raise errors.RefusedError(*refusals.LINK)
    elif addresses.is_address(target):
        raise errors.RefusedError(*refusals.LINKED_CONTENT)


def check(node: etree._Element) -> None:
    """Refuses a relationship that is not listed or reaches outside.

    Args:
        node: One Relationship element.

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
        _check_inside(kind, target)
