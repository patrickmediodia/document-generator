"""Judges the instructions of Word fields.

The listed codes are those of ECMA-376 Part 1, section 17.16.5, and of Word's
own list of field codes, without the ones that fetch, run, embed or print
outside content. ADDIN holds data for citation tools.
"""

from collections.abc import Iterator
import re

from lxml import etree

from app import errors
from app.word.rules import addresses
from app.word.rules import instructions
from app.word.rules import refusals

_CODES = """
= ADDIN ADDRESSBLOCK ADVANCE ASK AUTHOR AUTONUM AUTONUMLGL AUTONUMOUT
AUTOTEXT AUTOTEXTLIST BARCODE BIBLIOGRAPHY CITATION COMMENTS COMPARE
CREATEDATE DATE DISPLAYBARCODE DOCPROPERTY DOCVARIABLE EDITTIME EQ
FILENAME FILESIZE FILLIN FORMCHECKBOX FORMDROPDOWN FORMTEXT GOTOBUTTON
GREETINGLINE HYPERLINK IF INDEX INFO KEYWORDS LASTSAVEDBY LISTNUM
MACROBUTTON MERGEBARCODE MERGEFIELD MERGEREC MERGESEQ NEXT NEXTIF
NOTEREF NUMCHARS NUMPAGES NUMWORDS PAGE PAGEREF PRINTDATE PRIVATE QUOTE
REF REVNUM SAVEDATE SECTION SECTIONPAGES SEQ SET SKIPIF STYLEREF SUBJECT
SYMBOL TA TC TEMPLATE TIME TITLE TOA TOC USERADDRESS USERINITIALS
USERNAME XE
"""
_LISTED = frozenset(_CODES.split())


def _link_arguments(arguments: str) -> Iterator[str]:
    """Yields what a HYPERLINK code can use as its address.

    Args:
        arguments: The code after its name.

    Yields:
        Each argument that does not belong to a switch.
    """
    # A quoted argument, a switch, or a word.
    token = r'"((?:[^"\\]|\\.)*)"?|(\\[A-Za-z*#@!](?![^\s"]))|([^\s"]+)'
    skip = False
    for quoted, switch, word in re.findall(token, arguments):
        if skip:
            skip = False
        elif switch:
            # These switches take an argument that is not an address.
            skip = switch.lower() in ("\\l", "\\o", "\\t", "\\*")
        else:
            # In a field code, a backslash stands before each real one.
            yield re.sub(r"\\(.)", r"\1", quoted or word)


def _check_instruction(code: str) -> None:
    first = re.match(r'\s*(=|[A-Za-z]+(?=[\s\\"]|$))', code)
    if first is None or first[1].upper() not in _LISTED:
        raise errors.RefusedError(*refusals.FIELD)
    if first[1].upper() == "HYPERLINK":
        for address in _link_arguments(code[first.end() :]):
            if not addresses.is_allowed_link(address):
                raise errors.RefusedError(*refusals.LINK)


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A code is not listed, is supplied by another field
            or links elsewhere.
    """
    for code in instructions.read(root):
        _check_instruction(code)
