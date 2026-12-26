"""Parses one XML part without reading anything outside it."""

from xml.parsers import expat

from lxml import etree

from app import errors
from app.word import refusals

# `parse` does not check this: its callers do, before they call it.
MAX_XML_BYTES = 20 * 1024 * 1024


class _TypeDeclaredError(Exception):
    """Stops reading at a type declaration."""


def _stop(*_: object) -> None:
    raise _TypeDeclaredError


def _declares_type(data: bytes) -> bool:
    """Looks for a type declaration in XML that may not parse as a whole.

    Returns:
        True if the XML declares a type.
    """
    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = _stop
    try:
        parser.Parse(data, True)
    except _TypeDeclaredError:
        return True
    except expat.ExpatError, LookupError, ValueError:
        return False
    return False


def parse(data: bytes) -> etree._Element:
    """Parses one XML part without reading anything outside it.

    Returns:
        The part's root element.

    Raises:
        errors.RefusedError: The part is not XML, declares a type or is beyond
            the parser's limits.
    """
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False
    )
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError as error:
        if error.code == etree.ErrorTypes.ERR_NO_MEMORY:
            raise errors.RefusedError(*refusals.TOO_LARGE) from error
        if _declares_type(data):
            raise errors.RefusedError(*refusals.TYPE_DECLARED) from error
        if error.code == etree.ErrorTypes.ERR_RESOURCE_LIMIT:
            raise errors.RefusedError(*refusals.TOO_LARGE) from error
        raise errors.RefusedError(*refusals.DAMAGED) from error
    if root.getroottree().docinfo.doctype:
        raise errors.RefusedError(*refusals.TYPE_DECLARED)
    return root
