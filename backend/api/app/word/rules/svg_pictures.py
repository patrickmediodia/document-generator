"""Judges the addresses and scripts inside SVG pictures."""

import re
import sys

from lxml import etree

from app import errors
from app import shared_models
from app.word import refusals

ROOT = "{http://www.w3.org/2000/svg}svg"
_METADATA = "{http://www.w3.org/2000/svg}metadata"
_XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
ADDRESS_ATTRIBUTES = ("href", "src", "althref")
_HTML = "{http://www.w3.org/1999/xhtml}"
# The attributes that HTML in a picture can have besides the addresses, which
# must stay within it, and "style". None of them can fetch or follow anything.
_HARMLESS_HTML_ATTRIBUTES = frozenset(
    (
        *("align", "alt", "bgcolor", "border", "cellpadding", "cellspacing"),
        *("class", "color", "colspan", "dir", "face", "height", "id", "lang"),
        *("rowspan", "size", "start", "style", "title", "type", "valign"),
        *("value", "width", "role", "tabindex", "nowrap", "span"),
        "{http://www.w3.org/XML/1998/namespace}lang",
        "{http://www.w3.org/XML/1998/namespace}space",
    )
)
# They name a namespace or a feature, note where something was, or label a
# thing. Nothing is fetched.
_NAMING_ATTRIBUTES = frozenset(
    (
        *("id", "class", "alt", "label", "title"),
        "requiredExtensions",
        "requiredFeatures",
        "{http://www.inkscape.org/namespaces/inkscape}export-filename",
        "{http://www.inkscape.org/namespaces/inkscape}label",
        "{http://www.w3.org/1999/xlink}role",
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
_EVENT = re.compile("on[a-z]*", re.IGNORECASE)
# An address that leaves the picture, as it starts.
_OUTSIDE = (
    r"(?:[a-z][a-z0-9+.-]*://|(?:https?|wss?|ftp|file|javascript):|[/\\]{2})"
)
_OUTSIDE_VALUE = re.compile(rf"\A\s*{_OUTSIDE}", re.IGNORECASE)
# One search over a list, however many values it has.
_OUTSIDE_IN_LIST = re.compile(rf"(?:\A|;)\s*{_OUTSIDE}", re.IGNORECASE)
# A value that is not a place in the picture, nor a raster picture held in the
# address, which cannot refer to anything.
_NOT_WITHIN = r"\s*(?=[^\s;])(?!#|data:image/(?:png|jpeg|gif)[;,])"
_VALUE_NOT_WITHIN = re.compile(r"\A(?!#|data:image/(?:png|jpeg|gif)[;,])")
_LIST_NOT_WITHIN = re.compile(rf"(?:\A|;){_NOT_WITHIN}")
# CSS drops one line break after an escape, and takes CR with LF as one.
_CSS_ESCAPE = re.compile(
    r"\\(?:([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?|(.))", re.DOTALL
)


def local_name(name: str) -> str:
    """Drops the namespace of a name.

    Returns:
        The rest, in lower case.
    """
    return name.rpartition("}")[2].lower()


def refuse_if(
    holds: object,
    refusal: tuple[shared_models.ErrorCode, str] = refusals.DRAWING,
) -> None:
    """Refuses the drawing, if a condition holds.

    Raises:
        errors.RefusedError: The condition holds.
    """
    if holds:
        raise errors.RefusedError(*refusal)


def _url_leads_outside(after: str) -> bool:
    """Judges the text that follows "url(" in a stylesheet.

    Returns:
        True if an address starts there that is not a place in the picture.
    """
    address = after.lstrip()
    quote = address[:1]
    if quote in ("'", '"'):
        # Only the same quote ends an empty address.
        return address[1:].lstrip()[:1] not in ("", "#", quote)
    return quote not in ("", "#", ")")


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


def _is_outside_address(value: str, *, is_list: bool) -> bool:
    # A browser drops tabs and line breaks, and what comes before an address.
    address = re.sub(r"[\t\r\n]", "", value)
    pattern = _OUTSIDE_IN_LIST if is_list else _OUTSIDE_VALUE
    return pattern.search(address) is not None


def _leaves(value: str, *, is_list: bool) -> bool:
    """Judges a value that is used as an address.

    Returns:
        True if it, or one of the values of a list, leads outside.
    """
    pattern = _LIST_NOT_WITHIN if is_list else _VALUE_NOT_WITHIN
    return pattern.search(value) is not None


def _is_naming(key: str) -> bool:
    return key in _NAMING_ATTRIBUTES or key.startswith(_NAMING_STARTS)


def _animated(node: etree._Element) -> str:
    target = node.get("attributeName", "").strip()
    return target.rpartition(":")[2].lower()


def _is_script(key: str, value: str) -> bool:
    """Checks for an event attribute, or an animation that would set one.

    Returns:
        True if it can run a script.
    """
    name = value.strip() if key == "attributeName" else key
    # Event attributes are letters only, and have no namespace.
    return _EVENT.fullmatch(name) is not None


def _check_html(key: str, value: str) -> None:
    """Refuses what HTML in a picture could use to fetch or follow something.

    Args:
        key: The attribute's name.
        value: Its value.
    """
    if key in ADDRESS_ATTRIBUTES:
        refuse_if(_leaves(value, is_list=False))
    else:
        refuse_if(
            not (
                key in _HARMLESS_HTML_ATTRIBUTES
                or key.startswith(("data-", "aria-"))
            )
        )


def _check_attribute(
    node: etree._Element, key: str, value: str, *, in_metadata: bool
) -> None:
    refuse_if(key in (_XML_BASE, "ping"))
    refuse_if(_is_script(key, value), refusals.SCRIPT)
    is_html = str(node.tag).startswith(_HTML)
    if is_html:
        _check_html(key, value)
    # A backslash can spell out "url" or "@import" in another way.
    refuse_if(_fetches(value) or _fetches(_CSS_ESCAPE.sub(_character, value)))
    is_list = key == "values"
    # An animation gives each of these to the address that it changes.
    if key in _ANIMATION_VALUES and _animated(node) in ADDRESS_ATTRIBUTES:
        stripped = value.strip()
        refuse_if(stripped and _leaves(stripped, is_list=is_list))
    elif local_name(key) in ADDRESS_ATTRIBUTES:
        refuse_if(_leaves(value, is_list=False))
    elif not (is_html or in_metadata or _is_naming(key)):
        refuse_if(_is_outside_address(value, is_list=is_list))


def check(root: etree._Element) -> None:
    """Refuses an SVG picture that points outside itself.

    Args:
        root: The picture's root element.

    Raises:
        errors.RefusedError: It refers to something outside, or has a script.
    """
    # A stylesheet instruction stands beside the root element.
    refuse_if(root.xpath("/processing-instruction()"))
    described = {
        node
        for metadata in root.iter(_METADATA)
        for node in metadata.iter(etree.Element)
    }
    for node in root.iter(etree.Element):
        name = local_name(str(node.tag))
        refuse_if(name == "script", refusals.SCRIPT)
        if name == "style":
            # A browser reads only the stylesheet's own text, so an element
            # inside can split a word that it then reads whole.
            refuse_if(next(node.iterchildren(etree.Element), None) is not None)
            text = "".join(node.itertext())
            # No ordinary stylesheet has a backslash.
            refuse_if("\\" in text or _fetches(text))
        for key, value in node.items():
            _check_attribute(node, key, value, in_metadata=node in described)
