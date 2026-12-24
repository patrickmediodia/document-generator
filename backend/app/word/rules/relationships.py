"""Judges the relationships that tie a Word package's parts together.

The kinds are relationship types of ECMA-376 and of Microsoft's extensions to
it, as the Open XML SDK lists them.
"""

from lxml import etree

from app import errors
from app.word.rules import addresses
from app.word.rules import refusals

_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_MS = "http://schemas.microsoft.com/office/"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships/"
_HYPERLINK = f"{_OFFICE}hyperlink"
_TEMPLATE = f"{_OFFICE}attachedTemplate"
_EMBEDDED = ("/oleobject", "/control", "/activexcontrolbinary", "/afchunk")
_LISTED = frozenset(
    [
        _HYPERLINK,
        _TEMPLATE,
        *(
            _OFFICE + name
            for name in (
                "officeDocument",
                "styles",
                "settings",
                "fontTable",
                "font",
                "theme",
                "themeOverride",
                "numbering",
                "webSettings",
                "header",
                "footer",
                "footnotes",
                "endnotes",
                "comments",
                "image",
                "chart",
                "chartUserShapes",
                "diagramData",
                "diagramLayout",
                "diagramQuickStyle",
                "diagramColors",
                "glossaryDocument",
                "customXml",
                "customXmlProps",
                "extended-properties",
                "custom-properties",
                "printerSettings",
                # Only a chart's workbook, which is checked on its own.
                "package",
            )
        ),
        *(
            _MS + name
            for name in (
                "2007/relationships/customData",
                "2007/relationships/customDataProps",
                "2007/relationships/diagramDrawing",
                "2007/relationships/hdphoto",
                "2007/relationships/stylesWithEffects",
                "2011/relationships/chartColorStyle",
                "2011/relationships/chartStyle",
                "2011/relationships/commentsExtended",
                "2011/relationships/people",
                "2014/relationships/chartEx",
                "2016/09/relationships/commentsIds",
                "2018/08/relationships/commentsExtensible",
                "2019/05/relationships/documenttasks",
                "2020/02/relationships/classificationlabels",
                "2020/10/relationships/intelligence",
            )
        ),
        *(
            _PACKAGE + name
            for name in (
                "metadata/core-properties",
                "metadata/thumbnail",
                "digital-signature/origin",
                "digital-signature/signature",
                "digital-signature/certificate",
            )
        ),
    ]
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


def _check_inside(kind: str, target: str) -> None:
    if kind not in _LISTED:
        raise errors.RefusedError(*refusals.EXTRA_PART)
    if addresses.is_address(target):
        if kind == _HYPERLINK:
            raise errors.RefusedError(*refusals.LINK)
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
