"""Judges the addresses inside VML shapes and SVG pictures."""

from collections.abc import Iterator
import re

from lxml import etree

from app import errors
from app.word.rules import refusals

_SVG_ROOT = "{http://www.w3.org/2000/svg}svg"
_ADDRESS_ATTRIBUTES = ("href", "src", "althref")


def _local_name(name: str) -> str:
    return name.rpartition("}")[2].lower()


def _url_leads_outside(after: str) -> bool:
    """Judges the text that follows "url(" in a stylesheet.

    Returns:
        True if an address starts there that is not a place in the picture.
    """
    address = after.lstrip()
    if address.startswith(("'", '"')):
        address = address[1:].lstrip()
    # A quote or bracket here means that the address is empty.
    return address[:1] not in ("", "#", "'", '"', ")")


def _check_css(text: str) -> None:
    after_each_url = re.split(r"url\(", text, flags=re.IGNORECASE)[1:]
    # A backslash can spell out "url" or "@import" in another way.
    if (
        "\\" in text
        or "@import" in text.lower()
        or any(_url_leads_outside(after) for after in after_each_url)
    ):
        raise errors.RefusedError(*refusals.DRAWING)


def _check_svg_attribute(key: str, value: str) -> None:
    name = _local_name(key)
    if key == "{http://www.w3.org/XML/1998/namespace}base":
        raise errors.RefusedError(*refusals.DRAWING)
    if name in _ADDRESS_ATTRIBUTES:
        # A raster picture held in the address cannot refer to anything.
        picture = re.match(r"data:image/(png|jpeg|gif)[;,]", value)
        if not (value.startswith("#") or picture):
            raise errors.RefusedError(*refusals.DRAWING)
    elif name in ("style", "fill", "stroke", "filter", "mask", "clip-path"):
        _check_css(value)


def _check_svg(root: etree._Element) -> None:
    # A stylesheet instruction stands beside the root element.
    if root.xpath("/processing-instruction()"):
        raise errors.RefusedError(*refusals.DRAWING)
    for node in root.iter(etree.Element):
        if _local_name(str(node.tag)) == "style":
            _check_css("".join(node.itertext()))
        for key, value in node.items():
            _check_svg_attribute(key, value)


def _check_vml(nodes: Iterator[etree._Element]) -> None:
    relationship = (
        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    )
    for node in nodes:
        for key, value in node.items():
            # A relationship ID is judged with its relationship.
            if key.startswith(relationship):
                continue
            outside = value and not value.startswith("#")
            if outside and _local_name(key) in _ADDRESS_ATTRIBUTES:
                raise errors.RefusedError(*refusals.DRAWING)


def check(name: str, root: etree._Element) -> None:
    """Refuses a part with a drawing that points outside the document.

    Args:
        name: The part's lower-case name.
        root: The part's root element.

    Raises:
        errors.RefusedError: A shape or picture refers to something outside.
    """
    if root.tag == _SVG_ROOT or name.endswith(".svg"):
        _check_svg(root)
    elif name.endswith(".vml"):
        _check_vml(root.iter(etree.Element))
    else:
        _check_vml(
            root.iter(
                "{urn:schemas-microsoft-com:vml}*",
                "{urn:schemas-microsoft-com:office:office}*",
                "{urn:schemas-microsoft-com:office:word}*",
            )
        )
