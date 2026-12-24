"""Judges the instructions of Word fields.

The listed codes are those of ECMA-376 Part 1, section 17.16.5, and of Word's
own list of field codes, without the ones that fetch, run, embed or print
outside content. ADDIN holds data for citation tools.
"""

from collections.abc import Iterator
import dataclasses
import re

from lxml import etree

from app.word.rules import addresses
from app.word.rules import refusals

_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# Stands in a field's code for a field nested in it.
_NESTED = "\x00"
_LISTED = frozenset(
    (
        "= ADDIN ADDRESSBLOCK ADVANCE ASK AUTHOR AUTONUM AUTONUMLGL AUTONUMOUT "
        "AUTOTEXT AUTOTEXTLIST BARCODE BIBLIOGRAPHY CITATION COMMENTS COMPARE "
        "CREATEDATE DATE DISPLAYBARCODE DOCPROPERTY DOCVARIABLE EDITTIME EQ "
        "FILENAME FILESIZE FILLIN FORMCHECKBOX FORMDROPDOWN FORMTEXT "
        "GOTOBUTTON GREETINGLINE HYPERLINK IF INDEX INFO KEYWORDS LASTSAVEDBY "
        "LISTNUM MACROBUTTON MERGEBARCODE MERGEFIELD MERGEREC MERGESEQ NEXT "
        "NEXTIF NOTEREF NUMCHARS NUMPAGES NUMWORDS PAGE PAGEREF PRINTDATE "
        "PRIVATE QUOTE REF REVNUM SAVEDATE SECTION SECTIONPAGES SEQ SET SKIPIF "
        "STYLEREF SUBJECT SYMBOL TA TC TEMPLATE TIME TITLE TOA TOC "
        "USERADDRESS USERINITIALS USERNAME XE"
    ).split()
)


@dataclasses.dataclass
class _OpenField:
    """A field whose end has not been read."""

    current: list[str] = dataclasses.field(default_factory=list)
    deleted: list[str] = dataclasses.field(default_factory=list)
    # The instruction is over once the result starts.
    has_result: bool = False

    def instructions(self) -> Iterator[str]:
        """Yields the deleted and the current instruction, each on its own."""
        if self.deleted:
            yield "".join(self.deleted)
        if self.current or not self.deleted:
            yield "".join(self.current)


def _mark_nested(open_fields: list[_OpenField]) -> None:
    if open_fields and not open_fields[-1].has_result:
        open_fields[-1].current.append(_NESTED)


def _instructions(root: etree._Element) -> Iterator[str]:
    """Yields the instruction of every Word field in a part.

    A complex field spreads its instruction over several elements, and fields
    nest, so each open field collects its own text.

    Yields:
        Each instruction, with a mark where a nested field stands.
    """
    open_fields: list[_OpenField] = []
    for node in root.iter(
        f"{_WORD}fldSimple",
        f"{_WORD}fldChar",
        f"{_WORD}instrText",
        f"{_WORD}delInstrText",
    ):
        mark = node.get(f"{_WORD}fldCharType")
        if node.tag == f"{_WORD}fldSimple":
            _mark_nested(open_fields)
            yield node.get(f"{_WORD}instr", "")
        elif mark == "begin":
            _mark_nested(open_fields)
            open_fields.append(_OpenField())
        elif not open_fields:
            continue
        elif node.tag == f"{_WORD}instrText":
            open_fields[-1].current.append(node.text or "")
        elif node.tag == f"{_WORD}delInstrText":
            open_fields[-1].deleted.append(node.text or "")
        elif mark == "separate":
            open_fields[-1].has_result = True
        elif mark == "end":
            yield from open_fields.pop().instructions()
    for unclosed in reversed(open_fields):
        yield from unclosed.instructions()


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
        raise refusals.field()
    if first[1].upper() == "HYPERLINK":
        for address in _link_arguments(code[first.end() :]):
            if not addresses.is_allowed_link(address):
                raise refusals.link()


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A code is not listed, is supplied by another field
            or links elsewhere.
    """
    for code in _instructions(root):
        _check_instruction(code)
