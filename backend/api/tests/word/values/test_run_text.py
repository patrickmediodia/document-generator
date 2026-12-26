"""Tests how an answer's text is written as Word holds it."""

import string

from hypothesis import given
from hypothesis import strategies
from lxml import etree
import pytest

from app.word import markup
from app.word.values import run_text

ANY_TEXT = strategies.text(strategies.characters())
_KINDS = {f"{markup.WORD}br": "\n", f"{markup.WORD}tab": "\t"}


def _read_back(text: str) -> str:
    """Writes a run with the text, saves it and reads what it says.

    Returns:
        The text of the saved run.
    """
    run = etree.Element(f"{markup.WORD}r")
    run.extend(run_text.elements(text))
    saved = etree.fromstring(etree.tostring(run))
    return "".join(
        _KINDS.get(str(child.tag)) or child.text or "" for child in saved
    )


@pytest.mark.parametrize(
    "ending",
    ["\n", "\r\n", "\r", "\x0b", "\u0085", "\u2028", "\u2029"],
    ids=["lf", "crlf", "cr", "word", "next-line", "line", "paragraph"],
)
def test_reads_every_line_ending_as_one_line_break(ending: str) -> None:
    """Checks each way a line can end."""
    assert run_text.clean(f"a{ending}b") == "a\nb"


@pytest.mark.parametrize(
    "character",
    [
        "\x00",
        "\x08",
        "\x0c",
        "\x1f",
        chr(0xD83D),
        chr(0xDC00),
        "\ufffe",
        "\uffff",
    ],
    ids=ascii,
)
def test_leaves_out_characters_that_xml_cannot_hold(character: str) -> None:
    """Checks control characters, half an emoji and non-characters."""
    assert run_text.clean(f"a{character}b") == "ab"


def test_keeps_all_other_characters() -> None:
    """Checks markup characters, emoji, markers and unusual characters."""
    text = f"{string.punctuation} \t {{{{a}}}} \U0001f600 \x7f \ufffd"

    assert run_text.clean(text) == text


def test_writes_line_breaks_and_tabs_as_elements() -> None:
    """Checks the elements of a run."""
    elements = run_text.elements(" a\tb\n\nc ")

    assert [
        (etree.QName(element).localname, element.text) for element in elements
    ] == [
        ("t", " a"),
        ("tab", None),
        ("t", "b"),
        ("br", None),
        ("br", None),
        ("t", "c "),
    ]
    assert elements[0].get("{http://www.w3.org/XML/1998/namespace}space") == (
        "preserve"
    )


def test_writes_no_element_for_blank_text() -> None:
    """Checks that nothing is left behind."""
    assert not run_text.elements("")


@given(ANY_TEXT)
def test_saved_text_is_the_cleaned_answer(text: str) -> None:
    """Checks that any text is saved as text and read back."""
    assert _read_back(text) == run_text.clean(text)


@given(ANY_TEXT)
def test_cleaning_twice_changes_nothing(text: str) -> None:
    """Checks that cleaned text is stable."""
    cleaned = run_text.clean(text)

    assert run_text.clean(cleaned) == cleaned
