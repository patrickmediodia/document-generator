"""Reads the instruction of one Word field, a character at a time.

A `Field` is all that needs remembering of what has been read, so that two ways
of reading a document that leave a field alike can go on as one.

The listed codes are those of ECMA-376 Part 1, section 17.16.5, and of Word's
own list of field codes, without the ones that fetch, run, embed or print
outside content. ADDIN holds data for citation tools.
"""

from collections.abc import Callable
import enum
from typing import NamedTuple

from app import errors
from app.word import refusals
from app.word.rules import addresses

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
_LISTED_CODES = frozenset(_CODES.split())
_CODE_STARTS = frozenset(
    code[:length]
    for code in _LISTED_CODES
    for length in range(1, len(code) + 1)
)
# What parts two words of a link outside quotes. Word could read any other
# space as part of an argument.
_LINK_SPACES = frozenset(" \t\n\r")
# Stands in an address for what a nested field supplies.
_NESTED = "\x00"


class Mode(enum.StrEnum):
    """What the next character of an instruction can continue."""

    # The code itself, such as HYPERLINK.
    NAME = enum.auto()
    # Between two words.
    GAP = enum.auto()
    # A switch, after its backslash and after its letter.
    BACKSLASH = enum.auto()
    SWITCH = enum.auto()
    BEFORE_SWITCH_VALUE = enum.auto()
    # An argument without quotes, and after a backslash in it.
    WORD = enum.auto()
    WORD_ESCAPE = enum.auto()
    # An argument in quotes, and after a backslash in it.
    QUOTED = enum.auto()
    QUOTED_ESCAPE = enum.auto()
    # Nothing more in the instruction can matter.
    LISTED = enum.auto()
    # Past the separator.
    RESULT = enum.auto()


_IN_QUOTES = (Mode.QUOTED, Mode.QUOTED_ESCAPE)


class Field(NamedTuple):
    """What has been read of one open field."""

    mode: Mode = Mode.NAME
    # The name so far, the letter of a switch, or how far an address is judged.
    seen: str = ""
    # Whether arguments are addresses. Without a code, none are allowed.
    links: bool = False


LISTED = Field(Mode.LISTED)
RESULT = Field(Mode.RESULT)
# An address that is allowed, whatever follows.
_SAFE = ":"


def _judge(field: Field, seen: str, char: str) -> str:
    """Adds a character to an address.

    Returns:
        How far the address is judged.

    Raises:
        errors.RefusedError: It is not an allowed address, or the field takes
            none.
    """
    if seen == _SAFE:
        return _SAFE
    refusals.require_field(field.links)
    if not seen and char.isspace():
        return ""
    if (not seen and char == "#") or (
        char == ":" and seen in addresses.SCHEMES
    ):
        return _SAFE
    longer = seen + char.lower()
    if not any(scheme.startswith(longer) for scheme in addresses.SCHEMES):
        raise errors.RefusedError(*refusals.LINK)
    return longer


def _extend(field: Field, mode: Mode, char: str) -> Field:
    """Adds a character to an argument, and judges it as part of an address.

    Returns:
        The field after it.
    """
    return field._replace(mode=mode, seen=_judge(field, field.seen, char))


def _require_judged(address: str) -> None:
    """Refuses an argument that ended before its scheme did.

    Raises:
        errors.RefusedError: It is neither empty nor allowed.
    """
    if address not in ("", _SAFE):
        raise errors.RefusedError(*refusals.LINK)


def _finish(field: Field) -> None:
    """Judges a field whose instruction is over.

    Raises:
        errors.RefusedError: The name or the last argument is not allowed.
    """
    if field.mode is Mode.NAME:
        refusals.require_field(not field.seen or field.seen in _LISTED_CODES)
    elif field.mode in (Mode.BACKSLASH, Mode.WORD_ESCAPE, Mode.QUOTED_ESCAPE):
        # A backslash at the very end stands for itself.
        _judge(field, field.seen, "\\")
    elif field.mode in (Mode.WORD, Mode.QUOTED):
        _require_judged(field.seen)


def _in_name(field: Field, char: str) -> Field:
    if not field.seen:
        if char.isspace():
            return field
        if char == "=":
            return LISTED
        if char == "\\":
            return Field(Mode.BACKSLASH)
    elif char.isspace() or char in '\\"':
        return _after_name(field.seen, char)
    longer = field.seen + char.upper()
    refusals.require_field(char.isascii() and longer in _CODE_STARTS)
    return Field(seen=longer)


def _after_name(name: str, char: str) -> Field:
    refusals.require_field(name in _LISTED_CODES)
    if name != "HYPERLINK":
        return LISTED
    # The character that ends the name is also the first of the arguments.
    return _next(Field(Mode.GAP, links=True), char)


def _in_gap(field: Field, char: str) -> Field:
    if char.isspace():
        return field
    if char == '"':
        return field._replace(mode=Mode.QUOTED)
    if char == "\\":
        return field._replace(mode=Mode.BACKSLASH)
    return _extend(field, Mode.WORD, char)


def _after_backslash(field: Field, char: str) -> Field:
    if (char.isascii() and char.isalpha()) or char in "*#@!":
        return field._replace(mode=Mode.SWITCH, seen=char)
    # A backslash that starts no switch stands before a real character.
    return _continue_word(field, char)


def _after_switch(field: Field, char: str) -> Field:
    takes_value = field.seen.lower() in ("lot*" if field.links else "*@#")
    if char.isspace() or char == '"':
        gap = Field(Mode.GAP, links=field.links)
        if not takes_value:
            return _in_gap(gap, char)
        # The value of a switch is not an address, so it needs no judging.
        value = gap._replace(mode=Mode.BEFORE_SWITCH_VALUE, seen=_SAFE)
        return _before_switch_value(value, char)
    if takes_value and not field.links:
        # The value is attached to the switch.
        return field._replace(mode=Mode.WORD, seen=_SAFE)
    # Something is attached to the switch, so both are read as an argument.
    word = _extend(field._replace(seen=""), Mode.WORD, field.seen)
    return _extend(word, Mode.WORD, char)


def _before_switch_value(field: Field, char: str) -> Field:
    if char.isspace():
        return field
    if char == '"':
        return field._replace(mode=Mode.QUOTED)
    return _in_word(field, char)


def _in_word(field: Field, char: str) -> Field:
    if char == "\\":
        return field._replace(mode=Mode.WORD_ESCAPE)
    return _continue_word(field, char)


def _continue_word(field: Field, char: str) -> Field:
    """Ends an argument without quotes, or adds a character to it.

    Returns:
        The field after it.
    """
    if char.isspace() or char == '"':
        _finish(field)
        return _in_gap(Field(Mode.GAP, links=field.links), char)
    return _extend(field, Mode.WORD, char)


def _in_quotes(field: Field, char: str) -> Field:
    if char == "\\":
        return field._replace(mode=Mode.QUOTED_ESCAPE)
    if char == '"':
        _finish(field)
        return Field(Mode.GAP, links=field.links)
    return _extend(field, Mode.QUOTED, char)


def _after_quoted_escape(field: Field, char: str) -> Field:
    return _extend(field, Mode.QUOTED, char)


# How each mode reads the next character.
_READERS: dict[Mode, Callable[[Field, str], Field]] = {
    Mode.NAME: _in_name,
    Mode.GAP: _in_gap,
    Mode.BACKSLASH: _after_backslash,
    Mode.SWITCH: _after_switch,
    Mode.BEFORE_SWITCH_VALUE: _before_switch_value,
    Mode.WORD: _in_word,
    Mode.WORD_ESCAPE: _continue_word,
    Mode.QUOTED: _in_quotes,
    Mode.QUOTED_ESCAPE: _after_quoted_escape,
}


def _next(field: Field, char: str) -> Field:
    """Reads one character of an instruction.

    A switch is a backslash and one character. A quoted or bare argument is an
    address unless a switch takes it as its value, and a backslash in it stands
    before each real one.

    Returns:
        The field after it.

    Raises:
        errors.RefusedError: It is not allowed here.
    """
    # Spaces are rare, so they are asked about first.
    if (
        char.isspace()
        and char not in _LINK_SPACES
        and field.links
        and field.mode not in _IN_QUOTES
    ):
        raise errors.RefusedError(*refusals.LINK)
    return _READERS[field.mode](field, char)


def read(field: Field, text: str) -> Field:
    """Reads instruction text.

    Args:
        field: The field so far, before its result.
        text: The text.

    Returns:
        The field after the text.

    Raises:
        errors.RefusedError: The code is not listed or links elsewhere.
    """
    for char in text:
        if field is LISTED:
            break
        field = _next(field, char)
    return field


def nest(field: Field) -> Field:
    """Puts a nested field into an instruction or result.

    Returns:
        The outer field afterwards.

    Raises:
        errors.RefusedError: The nested field would supply part of the name, or
            an address.
    """
    if field in (LISTED, RESULT):
        return field
    refusals.require_field(field.mode is not Mode.NAME)
    return read(field, _NESTED)


def end_instruction(field: Field) -> None:
    """Judges a field at its separator or end.

    Raises:
        errors.RefusedError: The instruction is not allowed.
    """
    if field not in (LISTED, RESULT):
        _finish(field)
