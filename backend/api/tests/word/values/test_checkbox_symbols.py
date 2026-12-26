"""Tests which symbol and font a ticked or unticked checkbox shows."""

from hypothesis import given
from hypothesis import strategies
from lxml import etree
import pytest

from app.word import markup
from app.word.values import checkbox_symbols


@pytest.mark.parametrize(
    ("ticked", "character"), [(True, "\u2612"), (False, "\u2610")]
)
def test_shows_the_default_symbols(ticked: bool, character: str) -> None:
    """Checks a box whose document names no symbol."""
    symbol = checkbox_symbols.choose(ticked=ticked, code=None, font=None)

    assert symbol == checkbox_symbols.Symbol(ord(character), "MS Gothic", False)


@pytest.mark.parametrize(
    ("code", "font", "expected"),
    [
        ("2714", "Segoe UI Symbol", (0x2714, "Segoe UI Symbol", False)),
        ("00FE", "Wingdings", (0xF0FE, "Wingdings", True)),
        ("F0FE", "Wingdings", (0xF0FE, "Wingdings", True)),
        ("00a8", "wingdings", (0xF0A8, "wingdings", True)),
        ("0052", "Wingdings 2", (0xF052, "Wingdings 2", True)),
        ("0070", "Wingdings 3", (0xF070, "Wingdings 3", True)),
        ("0067", "Webdings", (0xF067, "Webdings", True)),
        ("00D6", "Symbol", (0xF0D6, "Symbol", True)),
        ("2714", None, (0x2714, "MS Gothic", False)),
        ("2714", "", (0x2714, "MS Gothic", False)),
    ],
)
def test_shows_the_symbol_of_the_document(
    code: str, font: str | None, expected: tuple[int, str, bool]
) -> None:
    """Checks custom fonts and symbol fonts."""
    symbol = checkbox_symbols.choose(ticked=True, code=code, font=font)

    assert (symbol.code, symbol.font, symbol.in_symbol_font) == expected


@pytest.mark.parametrize(
    "code", ["", "secret", "0000", "0007", "D800", "FFFF", "12345", "-1"]
)
def test_shows_the_default_for_a_code_that_is_no_character(code: str) -> None:
    """Checks codes that cannot be written."""
    assert checkbox_symbols.choose(
        ticked=True, code=code, font="Arial"
    ) == checkbox_symbols.choose(ticked=True, code=None, font=None)


def test_writes_an_ordinary_symbol_as_text() -> None:
    """Checks the element of a run."""
    element = checkbox_symbols.choose(
        ticked=False, code=None, font=None
    ).element()

    assert (element.tag, element.text) == (f"{markup.WORD}t", "\u2610")


def test_writes_a_symbol_font_as_a_word_symbol() -> None:
    """Checks that a symbol font's character is not written as text."""
    element = checkbox_symbols.choose(
        ticked=True, code="00FE", font="Wingdings"
    ).element()

    assert element.tag == f"{markup.WORD}sym"
    assert dict(element.attrib) == {
        f"{markup.WORD}font": "Wingdings",
        f"{markup.WORD}char": "F0FE",
    }
    assert element.text is None


@given(
    strategies.booleans(),
    strategies.none() | strategies.from_regex("[0-9A-F]{4}", fullmatch=True),
    strategies.sampled_from([None, "Wingdings", "MS Gothic"]),
)
def test_every_symbol_can_be_saved(
    ticked: bool, code: str | None, font: str | None
) -> None:
    """Checks that no code makes an element that XML cannot hold."""
    symbol = checkbox_symbols.choose(ticked=ticked, code=code, font=font)

    assert etree.tostring(symbol.element())
