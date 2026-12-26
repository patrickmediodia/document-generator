"""Chooses the symbol that a checkbox shows and how Word holds it."""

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


def _own(code: str, font: str) -> Symbol | None:
    """Reads the symbol that a document names.

    Returns:
        The symbol, or None if the code is not that of a visible character.
    """
    if not _CODE.fullmatch(code):
        return None
    number = int(code, 16)
    in_symbol_font = font.casefold() in _SYMBOL_FONTS
    if in_symbol_font and number < 0x100:
        number += 0xF000
    if number < 0x20 or not run_text.clean(chr(number)):
        return None
    return Symbol(number, font, in_symbol_font)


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
