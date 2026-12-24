"""Judges the instructions of Word fields.

The listed codes are those of ECMA-376 Part 1, section 17.16.5, and of Word's
own list of field codes, without the ones that fetch, run, embed or print
outside content. ADDIN holds data for citation tools.
"""

from collections.abc import Iterator
import itertools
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


# A quoted argument, a switch, or a bare word.
_ARGUMENT = re.compile(
    r'"(?P<quoted>(?:[^"\\]|\\.)*)"?'
    r'|(?P<switch>\\[A-Za-z*#@!](?![^\s"]))'
    r'|(?P<word>[^\s"]+)'
)
# The switches of HYPERLINK that take a value, which is not an address.
_SWITCHES_WITH_VALUE = ("\\l", "\\o", "\\t", "\\*")
# The most tracked changes that one instruction can hold.
MAX_CHANGES = 8


def _link_addresses(arguments: str) -> Iterator[str]:
    """Yields what a HYPERLINK code can use as its address.

    Args:
        arguments: The code after its name.

    Yields:
        Each argument that does not belong to a switch.
    """
    found = _ARGUMENT.finditer(arguments)
    for argument in found:
        switch = argument["switch"]
        if switch is None:
            text = argument["quoted"]
            if text is None:
                text = argument["word"]
            # In a field code, a backslash stands before each real one.
            yield re.sub(r"\\(.)", r"\1", text)
        elif switch.lower() in _SWITCHES_WITH_VALUE:
            next(found, None)


def _check_instruction(code: str) -> None:
    first = re.match(r'\s*(=|[A-Za-z]+(?=[\s\\"]|$))', code)
    if first is None or first[1].upper() not in _LISTED:
        raise errors.RefusedError(*refusals.FIELD)
    if first[1].upper() == "HYPERLINK":
        for address in _link_addresses(code[first.end() :]):
            if not addresses.is_allowed_link(address):
                raise errors.RefusedError(*refusals.LINK)


def _versions(pieces: list[instructions.Piece]) -> Iterator[str]:
    """Yields the instruction for each way of accepting and rejecting.

    Args:
        pieces: The instruction and the changes each piece depends on.

    Yields:
        The text that Word shows after each choice.

    Raises:
        errors.RefusedError: There are too many changes to try each choice.
    """
    changes = list({change for piece in pieces for change in piece.changes})
    if len(changes) > MAX_CHANGES:
        raise errors.RefusedError(*refusals.FIELD)
    for choice in itertools.product((True, False), repeat=len(changes)):
        accepted = dict(zip(changes, choice))
        yield "".join(
            piece.text
            for piece in pieces
            if all(accepted[change] == change.adds for change in piece.changes)
        )


def _runs_nothing(code: str) -> bool:
    """Checks for an instruction without a name, only switches at most.

    Returns:
        True if it is blank or starts with a switch.
    """
    return not code.strip() or code.lstrip().startswith("\\")


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A code is not listed, is supplied by another field
            or links elsewhere, or a field is not as Word writes it.
    """
    for pieces in instructions.read(root):
        tracked = any(piece.changes for piece in pieces)
        for code in _versions(pieces):
            # Some choices of changes remove the name and leave no field code.
            if not (tracked and _runs_nothing(code)):
                _check_instruction(code)
