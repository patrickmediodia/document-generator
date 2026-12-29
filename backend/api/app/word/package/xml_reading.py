"""Parses one XML part without reading anything outside it."""

import codecs
import re
from xml.parsers import expat

from lxml import etree

from app import errors
from app.word import refusals

# `parse` does not check this: its callers do, before they call it.
MAX_XML_BYTES = 20 * 1024 * 1024
_UTF16_MARKS = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
_DECLARATION = re.compile(
    r"""\ufeff?<\?xml version=["']1\.\d["'] encoding=["']([\w.-]+)["']""",
    re.ASCII,
)
_NAMES_AN_ENCODING = re.compile(r"encoding\s*=", re.IGNORECASE)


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


def _is_read_one_way(data: bytes) -> bool:
    """Tells whether every XML reader takes the same encoding for a part.

    LibreOffice does not look for the encoding as the app's reader does, and
    takes one that is only named in a comment.

    Returns:
        True for UTF-8, or UTF-16 with its mark, that declares just that or
        names no encoding anywhere.
    """
    codec = "utf-16" if data.startswith(_UTF16_MARKS) else "utf-8"
    try:
        text = data.decode(codec)
    except UnicodeDecodeError:
        return False
    # UTF-32 and UTF-16 without its mark can pass as UTF-8 or UTF-16.
    if "\0" in text:
        return False
    declared = _DECLARATION.match(text)
    if declared:
        return declared[1].lower() == codec
    return _NAMES_AN_ENCODING.search(text) is None


def parse(data: bytes) -> etree._Element:
    """Parses one XML part without reading anything outside it.

    Returns:
        The part's root element.

    Raises:
        errors.RefusedError: The part is not XML, declares a type, can be read
            in two ways or is beyond the parser's limits.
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
    if not _is_read_one_way(data):
        raise errors.RefusedError(*refusals.DAMAGED)
    return root
