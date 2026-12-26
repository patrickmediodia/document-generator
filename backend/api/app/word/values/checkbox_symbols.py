"""Reads a checkbox's settings and chooses the symbol that it shows."""

import dataclasses
import re

from lxml import etree

from app.word import markup
from app.word.values import run_text

_FONT = "MS Gothic"
_TICKED = 0x2612
_UNTICKED = 0x2610
# Fonts whose characters Word places in the private range from F000.
_SYMBOL_FONTS = (
    "symbol",
    "webdings",
    "wingdings",
    "wingdings 2",
    "wingdings 3",
)
_CODE = re.compile("[0-9A-Fa-f]{1,4}")


@dataclasses.dataclass(frozen=True)
class Symbol:
    """A character in a font."""

    code: int
    font: str
    in_symbol_font: bool

    def element(self) -> etree._Element:
        """Builds what a run holds to show the symbol.

        The run must also name the font.

        Returns:
            A Word symbol for a symbol font, and otherwise a text element.
        """
        if self.in_symbol_font:
            return etree.Element(
                f"{markup.WORD}sym",
                {
                    f"{markup.WORD}font": self.font,
                    f"{markup.WORD}char": f"{self.code:04X}",
                },
            )
        element = etree.Element(f"{markup.WORD}t")
        element.text = chr(self.code)
        return element


def number(code: str) -> int | None:
    """Reads the hexadecimal code of a character.

    Returns:
        The number, or None if it is no such code.
    """
    return int(code, 16) if _CODE.fullmatch(code) else None


def is_symbol_font_code(code: str | None) -> bool:
    """Checks for a code that a symbol font would use.

    Without its font, such a code would show a letter or nothing.

    Returns:
        True if it is below 0100 or in the private range from F000 to F0FF.
    """
    value = number(code or "")
    return value is not None and (value < 0x100 or 0xF000 <= value <= 0xF0FF)


def _own(code: str, font: str) -> Symbol | None:
    """Reads the symbol that a document names.

    Returns:
        The symbol, or None if the code is not that of a visible character.
    """
    value = number(code)
    if value is None:
        return None
    in_symbol_font = font.casefold() in _SYMBOL_FONTS
    if in_symbol_font and value < 0x100:
        value += 0xF000
    if value < 0x20 or not run_text.clean(chr(value)):
        return None
    return Symbol(value, font, in_symbol_font)


def setting(node: etree._Element, name: str) -> str | None:
    """Reads one setting of a checkbox control, for reading and filling.

    LibreOffice names a setting in Word's main namespace, mostly when the box
    stands alone, and Word in the one of checkboxes, which counts first.

    Args:
        node: The state, or the symbol of one state.
        name: The setting, such as `val`.

    Returns:
        Its value, or None if the node does not name it.
    """
    return node.get(
        f"{markup.WORD_2010}{name}", node.get(f"{markup.WORD}{name}")
    )


def choose(*, ticked: bool, code: str | None, font: str | None) -> Symbol:
    """Chooses the symbol for one checkbox.

    Args:
        ticked: Whether the box is to be ticked.
        code: The hexadecimal code that the document names for this state.
        font: The font that the document names for this state.

    Returns:
        The document's own symbol, or else the default one of Word.
    """
    own = _own(code or "", font or _FONT)
    return own or Symbol(_TICKED if ticked else _UNTICKED, _FONT, False)
