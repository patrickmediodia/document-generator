"""Finds the names that one field's instruction holds."""

import re
import urllib.parse

from app.word.fields import left_names

# A field's code ends at a space, a quote or a switch.
_CODE_NAME = re.compile(r'\s*([^\s"\\]*)')
_MERGE_NAME = re.compile(r'\s*(?:"([^"]*)"|([^\s"\\]+))?')
# Fields of a mail merge letter that stand for several of its columns.
_MERGE_BLOCKS = {
    "ADDRESSBLOCK": "AddressBlock",
    "GREETINGLINE": "GreetingLine",
}
# The words of an instruction: quoted, a switch, bare, or what parts them.
_WORDS = re.compile(r'"(?:\\.|[^"\\])*"?|\\.?|[^\s"\\]+|\s+', re.DOTALL)


def _without_tooltip(switches: str) -> str:
    """Leaves out what a link shows when the pointer rests on it.

    Returns:
        The rest of the instruction of a HYPERLINK field.
    """
    kept: list[str] = []
    is_tooltip = False
    for word in _WORDS.findall(switches):
        if word.lower() == "\\o":
            is_tooltip = True
        elif not is_tooltip:
            kept.append(word)
        elif not word.isspace():
            is_tooltip = False
    return "".join(kept)


def add(
    names: left_names.LeftNames,
    instruction: str,
    where: left_names.Where | None,
) -> None:
    """Takes in one field's instruction.

    Args:
        names: Takes in what is found.
        instruction: The whole instruction.
        where: The kind of place, if the part decides it.
    """
    # It matches at the start, as every part of it is optional.
    _, written, rest = _CODE_NAME.split(instruction, maxsplit=1)
    code = written.upper()
    if where is not None:
        names.add_markers(where, urllib.parse.unquote(instruction))
    elif code == "HYPERLINK":
        address = urllib.parse.unquote(_without_tooltip(rest))
        names.add_markers(left_names.Where.LINK, address)
    elif code == "MERGEFIELD":
        # It matches at the start, as every part of it is optional.
        _, quoted, bare, switches = _MERGE_NAME.split(rest, maxsplit=1)
        names.add(left_names.Where.FIELD, quoted or bare or "")
        names.add_markers(left_names.Where.INSTRUCTION, switches)
    elif code in _MERGE_BLOCKS:
        names.add(left_names.Where.FIELD, _MERGE_BLOCKS[code])
        names.add_markers(left_names.Where.INSTRUCTION, rest)
    else:
        names.add_markers(left_names.Where.INSTRUCTION, instruction)
