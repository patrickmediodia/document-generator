"""Reads the instruction of one Word field, a character at a time.

A `Field` is all that needs remembering of what has been read, so that two ways
of reading a document that leave a field alike can go on as one.

The listed codes are those of ECMA-376 Part 1, section 17.16.5, and of Word's
own list of field codes, without the ones that fetch, run, embed or print
outside content. ADDIN holds data for citation tools.
"""

from typing import NamedTuple

from app import errors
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
_LISTED_CODES = frozenset(_CODES.split())
_CODE_STARTS = frozenset(
    code[:length]
    for code in _LISTED_CODES
    for length in range(1, len(code) + 1)
)
_SCHEMES = ("http", "https", "mailto", "tel")
# What parts two words of a link outside quotes. Word could read any other
# space as part of an argument.
_LINK_SPACES = frozenset(" \t\n\r")
# Stands in an address for what a nested field supplies.
_NESTED = "\x00"


class Field(NamedTuple):
    """What has been read of one open field.

    Its mode is "name" while the code is read, then "listed" when nothing more
    can matter, or "result" past the separator. The arguments of HYPERLINK, and
    the switches of a field without a code, have the modes of `_argument`.
    """

    mode: str = "name"
    # The name so far, or how far the address has been judged.
    seen: str = ""
    # Whether arguments are addresses. Without a code, none are allowed.
    links: bool = False


LISTED = Field("listed")
RESULT = Field("result")
# An address that is allowed, whatever follows.
_SAFE = ":"


def _require(holds: bool) -> None:
    """Refuses a field whose code is not allowed.

    Raises:
        errors.RefusedError: The condition does not hold.
    """
    if not holds:
        raise errors.RefusedError(*refusals.FIELD)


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
    _require(field.links)
    if not seen and char.isspace():
        return ""
    if (not seen and char == "#") or (char == ":" and seen in _SCHEMES):
        return _SAFE
    longer = seen + char.lower()
    if not any(scheme.startswith(longer) for scheme in _SCHEMES):
        raise errors.RefusedError(*refusals.LINK)
    return longer


def _finish(field: Field) -> None:
    """Judges a field whose instruction is over.

    Raises:
        errors.RefusedError: The name or the last argument is not allowed.
    """
    if field.mode == "name":
        _require(not field.seen or field.seen in _LISTED_CODES)
    elif field.mode in ("\\", "escape", "quoted escape"):
        # A backslash at the very end stands for itself.
        _judge(field, field.seen, "\\")
    elif field.mode in ("word", "quoted") and field.seen not in ("", _SAFE):
        raise errors.RefusedError(*refusals.LINK)


def _name(field: Field, char: str) -> Field:
    if not field.seen:
        if char.isspace():
            return field
        if char == "=":
            return LISTED
        if char == "\\":
            return Field("\\")
    elif char.isspace() or char in '\\"':
        _require(field.seen in _LISTED_CODES)
        if field.seen != "HYPERLINK":
            return LISTED
        return _argument(Field("gap", links=True), char)
    longer = field.seen + char.upper()
    _require(char.isascii() and longer in _CODE_STARTS)
    return Field(seen=longer)


def _word(field: Field, seen: str, char: str) -> Field:
    return field._replace(mode="word", seen=_judge(field, seen, char))


def _between(field: Field, char: str) -> Field:
    """Reads a character that no argument holds yet.

    Returns:
        The field after it.
    """
    # The value of a switch is not an address, so it needs no judging.
    seen = _SAFE if field.mode == "value" else ""
    if char.isspace():
        return field
    if char == '"':
        return field._replace(mode="quoted", seen=seen)
    if char == "\\":
        mode = "escape" if field.mode == "value" else "\\"
        return field._replace(mode=mode, seen=seen)
    return _word(field, seen, char)


def _argument(field: Field, char: str) -> Field:
    """Reads a character of the arguments.

    A switch is a backslash and one character. A quoted or bare argument is an
    address unless a switch takes it as its value, and a backslash in it stands
    before each real one.

    Returns:
        The field after it.
    """
    mode = field.mode
    if (
        field.links
        and mode not in ("quoted", "quoted escape")
        and char.isspace()
        and char not in _LINK_SPACES
    ):
        raise errors.RefusedError(*refusals.LINK)
    if mode in ("gap", "value"):
        return _between(field, char)
    if mode == "quoted":
        if char == "\\":
            return field._replace(mode="quoted escape")
        if char == '"':
            _finish(field)
            return field._replace(mode="gap", seen="")
        return field._replace(seen=_judge(field, field.seen, char))
    if mode == "quoted escape":
        seen = _judge(field, field.seen, char)
        return field._replace(mode="quoted", seen=seen)
    # A switch, whose letter is the second character of the mode.
    is_switch = len(mode) == len("\\x")
    takes_value = is_switch and mode[1].lower() in (
        "lot*" if field.links else "*@#"
    )
    if char.isspace() or char == '"':
        if not is_switch:
            _finish(field)
        gap = field._replace(mode="value" if takes_value else "gap", seen="")
        return _between(gap, char)
    if mode == "\\" and (char.isascii() and char.isalpha() or char in "*#@!"):
        return field._replace(mode=f"\\{char}")
    if is_switch:
        # Something is attached to the switch.
        if takes_value and not field.links:
            return field._replace(mode="word", seen=_SAFE)
        return _word(field, _judge(field, field.seen, mode[1]), char)
    if mode == "word" and char == "\\":
        return field._replace(mode="escape")
    return _word(field, field.seen, char)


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
        if field.mode == "name":
            field = _name(field, char)
        else:
            field = _argument(field, char)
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
    _require(field.mode != "name")
    return read(field, _NESTED)


def end_instruction(field: Field) -> None:
    """Judges a field at its separator or end.

    Raises:
        errors.RefusedError: The instruction is not allowed.
    """
    if field not in (LISTED, RESULT):
        _finish(field)
