"""Judges the addresses inside SVG pictures."""

import re
import sys

from lxml import etree

from app import errors
from app.word import refusals

ROOT = "{http://www.w3.org/2000/svg}svg"
_METADATA = "{http://www.w3.org/2000/svg}metadata"
_XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
ADDRESS_ATTRIBUTES = ("href", "src", "althref")
# HTML's further address attributes, which HTML inside a picture can have.
_HTML_ADDRESS_ATTRIBUTES = frozenset(
    (
        *("action", "background", "codebase", "data", "formaction"),
        *("poster", "srcdoc", "srcset"),
    )
)
# They name a namespace or a feature, or label a thing. Nothing is fetched.
_NAMING_ATTRIBUTES = frozenset(
    (
        "id",
        "class",
        "requiredExtensions",
        "requiredFeatures",
        "{http://www.inkscape.org/namespaces/inkscape}label",
        "{http://www.w3.org/1999/xlink}title",
        "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation",
    )
)
_NAMING_STARTS = (
    "data-",
    "aria-",
    "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}",
)
_ANIMATION_VALUES = ("from", "to", "by", "values")
# An address that leaves the picture, as it starts.
_OUTSIDE = re.compile(
    r"[a-z][a-z0-9+.-]*://|(https?|wss?|ftp|file|javascript):|[/\\]{2}",
    re.IGNORECASE,
)
_CSS_ESCAPE = re.compile(r"\\(?:([0-9a-fA-F]{1,6})[ \t\r\n\f]?|(.))", re.DOTALL)


def local_name(name: str) -> str:
    """Drops the namespace of a name.

    Returns:
        The rest, in lower case.
    """
    return name.rpartition("}")[2].lower()


def refuse_if(leads_outside: object) -> None:
    """Refuses the drawing, if a condition holds.

    Raises:
        errors.RefusedError: The condition holds.
    """
    if leads_outside:
        raise errors.RefusedError(*refusals.DRAWING)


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


def _fetches(text: str) -> bool:
    """Looks for the ways in which a style names something to fetch.

    Returns:
        True if the text imports a stylesheet or a set of pictures, or has a
        "url(" that leads outside.
    """
    lower = text.lower()
    after_each_url = lower.split("url(")[1:]
    return (
        "@import" in lower
        or "image-set(" in lower
        or any(_url_leads_outside(after) for after in after_each_url)
    )


def _character(escape: re.Match[str]) -> str:
    if escape[1] is None:
        return str(escape[2])
    number = int(escape[1], 16)
    return chr(number) if number <= sys.maxunicode else "\ufffd"


def _is_within(value: str) -> bool:
    # A raster picture held in the address cannot refer to anything.
    picture = re.match(r"data:image/(png|jpeg|gif)[;,]", value)
    return value.startswith("#") or picture is not None


def _is_outside_address(value: str) -> bool:
    # A browser drops tabs and line breaks, and what comes before an address.
    address = re.sub(r"[\t\r\n]", "", value).lstrip()
    return _OUTSIDE.match(address) is not None


def _is_naming(key: str) -> bool:
    return key in _NAMING_ATTRIBUTES or key.startswith(_NAMING_STARTS)


def _is_address_attribute(key: str) -> bool:
    name = local_name(key)
    return name in ADDRESS_ATTRIBUTES or key in _HTML_ADDRESS_ATTRIBUTES


def _animates_address(node: etree._Element) -> bool:
    target = node.get("attributeName", "").strip()
    return target.rpartition(":")[2].lower() in ADDRESS_ATTRIBUTES


def _check_svg_value(value: str, *, is_address: bool, is_naming: bool) -> None:
    """Judges one value of an attribute.

    Args:
        value: The value.
        is_address: True if all of it is an address.
        is_naming: True if an address in it is only a name.
    """
    # A backslash can spell out "url" or "@import" in another way.
    refuse_if(_fetches(value) or _fetches(_CSS_ESCAPE.sub(_character, value)))
    if is_address:
        refuse_if(not _is_within(value))
    elif not is_naming:
        refuse_if(_is_outside_address(value))


def _check_svg_attribute(
    node: etree._Element, key: str, value: str, *, in_metadata: bool
) -> None:
    refuse_if(key == _XML_BASE)
    parts = value.split(";") if key == "values" else [value]
    is_address = _is_address_attribute(key)
    # An animation gives each of these to the address that it changes.
    if key in _ANIMATION_VALUES and _animates_address(node):
        parts = [part.strip() for part in parts if part.strip()]
        is_address = True
    is_naming = in_metadata or _is_naming(key)
    for part in parts:
        _check_svg_value(part, is_address=is_address, is_naming=is_naming)


def check(root: etree._Element) -> None:
    """Refuses an SVG picture that points outside itself.

    Args:
        root: The picture's root element.

    Raises:
        errors.RefusedError: It refers to something outside.
    """
    # A stylesheet instruction stands beside the root element.
    refuse_if(root.xpath("/processing-instruction()"))
    described = {
        node
        for metadata in root.iter(_METADATA)
        for node in metadata.iter(etree.Element)
    }
    for node in root.iter(etree.Element):
        if local_name(str(node.tag)) == "style":
            text = "".join(node.itertext())
            # No ordinary stylesheet has a backslash.
            refuse_if("\\" in text or _fetches(text))
        for key, value in node.items():
            _check_svg_attribute(
                node, key, value, in_metadata=node in described
            )
