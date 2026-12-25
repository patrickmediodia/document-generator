"""Tests ticking and unticking checkbox controls."""

import documents
import filled
from lxml import etree
import pytest

GOTHIC = '<w:rPr><w:rFonts w:ascii="MS Gothic"/><w:b/></w:rPr>'


def _box(checked: str = "0", states: str = "", content: str = "") -> str:
    content = content or f"<w:r>{GOTHIC}<w:t>\u2610</w:t></w:r>"
    return (
        '<w:p><w:sdt><w:sdtPr><w:tag w:val="a"/><w14:checkbox>'
        f'<w14:checked w14:val="{checked}"/>{states}</w14:checkbox></w:sdtPr>'
        f"<w:sdtContent>{content}</w:sdtContent></w:sdt></w:p>"
    )


def _states(code: str, font: str) -> str:
    return "".join(
        f'<w14:{state} w14:val="{code}" w14:font="{font}"/>'
        for state in ("checkedState", "uncheckedState")
    )


def _fill(body: str, ticked: bool) -> etree._Element:
    data = filled.fill(documents.docx(body), {"name:a": ticked})
    return filled.part(data)


def _checked(root: etree._Element) -> str | None:
    (checked,) = filled.find(root, ".//w14:checked")
    return checked.get(filled.qualified("w14:val"))


@pytest.mark.parametrize(
    ("ticked", "symbol", "value"),
    [(True, "\u2612", "1"), (False, "\u2610", "0")],
)
def test_shows_the_answer(ticked: bool, symbol: str, value: str) -> None:
    """Checks the default symbols and the stored state."""
    root = _fill(_box(checked="1" if not ticked else "0"), ticked)

    assert filled.paragraphs(root) == [symbol]
    assert _checked(root) == value
    (fonts,) = filled.find(root, ".//w:sdtContent/w:r/w:rPr/w:rFonts")
    assert fonts.get(filled.qualified("w:ascii")) == "MS Gothic"
    assert filled.find(root, ".//w:sdtContent/w:r/w:rPr/w:b")


def test_leaves_a_box_that_already_shows_the_answer() -> None:
    """Checks that its content is not rewritten."""
    content = f'<w:r w:rsidR="1">{GOTHIC}<w:t>\u2610</w:t></w:r>'

    root = _fill(_box(content=content), ticked=False)

    (run,) = filled.find(root, ".//w:sdtContent/w:r")
    assert run.get(filled.qualified("w:rsidR")) == "1"


@pytest.mark.parametrize("code", ["00FE", "F0FE"])
def test_writes_a_symbol_font_as_a_symbol(code: str) -> None:
    """Checks Wingdings."""
    root = _fill(_box(states=_states(code, "Wingdings")), ticked=True)

    (symbol,) = filled.find(root, ".//w:sdtContent/w:r/w:sym")
    assert symbol.get(filled.qualified("w:char")) == "F0FE"
    assert symbol.get(filled.qualified("w:font")) == "Wingdings"
    assert not filled.find(root, ".//w:sdtContent//w:t")


def test_shows_a_custom_symbol_of_the_document() -> None:
    """Checks another font."""
    root = _fill(_box(states=_states("2714", "Segoe UI Symbol")), ticked=True)

    assert filled.paragraphs(root) == ["\u2714"]
    (fonts,) = filled.find(root, ".//w:sdtContent/w:r/w:rPr/w:rFonts")
    assert fonts.get(filled.qualified("w:hAnsi")) == "Segoe UI Symbol"


def test_fills_a_box_that_names_no_state() -> None:
    """Checks a control without checked element and content."""
    body = (
        '<w:p><w:sdt><w:sdtPr><w:tag w:val="a"/><w14:checkbox/></w:sdtPr>'
        "<w:sdtContent><w:r/></w:sdtContent></w:sdt></w:p>"
    )

    root = _fill(body, ticked=True)

    assert filled.paragraphs(root) == ["\u2612"]
    assert _checked(root) == "1"


def test_names_the_font_of_a_run_that_has_no_settings() -> None:
    """Checks a box whose only run is plain text."""
    root = _fill(_box(content=documents.paragraph_run("x")), ticked=True)

    assert filled.paragraphs(root) == ["\u2612"]
    (fonts,) = filled.find(root, ".//w:sdtContent/w:r/w:rPr/w:rFonts")
    assert fonts.get(filled.qualified("w:eastAsia")) == "MS Gothic"
