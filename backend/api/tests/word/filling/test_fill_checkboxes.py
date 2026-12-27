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


def _saved_by_libreoffice(checked: str, shown: str, states: str = "") -> str:
    """Builds a box that stands alone, as LibreOffice saves it.

    Returns:
        The control's XML.
    """
    states = states or (
        '<w14:checkedState w:val="2612"/><w14:uncheckedState w:val="2610"/>'
    )
    return (
        '<w:sdt><w:sdtPr><w:tag w:val="a"/><w14:checkbox>'
        f'<w14:checked w:val="{checked}"/>{states}</w14:checkbox></w:sdtPr>'
        f"<w:sdtContent><w:p><w:r>{GOTHIC}<w:t>{shown}</w:t></w:r></w:p>"
        "</w:sdtContent></w:sdt>"
    )


@pytest.mark.parametrize(
    ("ticked", "symbol", "value"),
    [(True, "\u2612", "1"), (False, "\u2610", "0")],
)
def test_leaves_one_state_in_a_box_from_libreoffice(
    ticked: bool, symbol: str, value: str
) -> None:
    """Checks that only w14's value is left, and that the symbol fits it."""
    body = _saved_by_libreoffice("0" if ticked else "1", "\u2610")

    root = _fill(body, ticked)

    (checked,) = filled.find(root, ".//w14:checked")
    assert dict(checked.attrib) == {filled.qualified("w14:val"): value}
    assert filled.paragraphs(root) == [symbol]


@pytest.mark.parametrize("space", ["w", "w14"])
def test_reads_the_symbol_and_font_in_either_namespace(space: str) -> None:
    """Checks a box's own symbol, as Word and as LibreOffice name it."""
    states = f'<w14:checkedState {space}:val="00FE" {space}:font="Wingdings"/>'

    root = _fill(_saved_by_libreoffice("0", "\u2610", states), ticked=True)

    (symbol,) = filled.find(root, ".//w:sdtContent/w:p/w:r/w:sym")
    assert symbol.get(filled.qualified("w:char")) == "F0FE"
    assert symbol.get(filled.qualified("w:font")) == "Wingdings"


def _wingdings_from_libreoffice(checked: str, code: str) -> str:
    """Builds a Wingdings box as LibreOffice saves it, without a font's name.

    Returns:
        The control's XML, showing the symbol of the code.
    """
    content = (
        '<w:p><w:r><w:rPr><w:rFonts w:ascii="Wingdings"/></w:rPr>'
        f'<w:sym w:font="Wingdings" w:char="{code}"/></w:r></w:p>'
    )
    return (
        '<w:sdt><w:sdtPr><w:tag w:val="a"/><w14:checkbox>'
        f'<w14:checked w:val="{checked}"/><w14:checkedState w:val="00FE"/>'
        '<w14:uncheckedState w:val="00A8"/></w14:checkbox></w:sdtPr>'
        f"<w:sdtContent>{content}</w:sdtContent></w:sdt>"
    )


@pytest.mark.parametrize(
    ("checked", "shown", "ticked", "wanted"),
    [
        ("0", "f0a8", True, "F0FE"),
        ("1", "f0fe", False, "F0A8"),
        ("0", "f0a8", False, "f0a8"),
    ],
    ids=["tick", "untick", "left-alone"],
)
def test_takes_an_unnamed_font_from_the_symbol_shown(
    checked: str, shown: str, ticked: bool, wanted: str
) -> None:
    """Checks that the box's own symbols keep their font."""
    root = _fill(_wingdings_from_libreoffice(checked, shown), ticked)

    (symbol,) = filled.find(root, ".//w:sdtContent/w:p/w:r/w:sym")
    assert symbol.get(filled.qualified("w:char")) == wanted
    assert symbol.get(filled.qualified("w:font")) == "Wingdings"


def test_names_the_default_font_for_a_symbol_that_is_not_shown() -> None:
    """Checks a box without a font that shows neither of its symbols."""
    states = (
        '<w14:checkedState w:val="2714"/><w14:uncheckedState w:val="2716"/>'
    )

    root = _fill(_saved_by_libreoffice("0", "\u2610", states), ticked=True)

    (fonts,) = filled.find(root, ".//w:sdtContent/w:p/w:r/w:rPr/w:rFonts")
    assert fonts.get(filled.qualified("w:ascii")) == "MS Gothic"


def _two_fonts_from_libreoffice(*, alone: bool, ticked: bool) -> str:
    """Builds a box with a Wingdings tick and the usual empty box, as saved.

    LibreOffice names neither font. A box alone in its paragraph shows a
    symbol, and one inside a line shows text.

    Returns:
        The paragraph or control's XML.
    """
    font = "Wingdings" if ticked else "MS Gothic"
    shown = "<w:t>\u2610</w:t>"
    if ticked and alone:
        shown = '<w:sym w:font="Wingdings" w:char="f0fc"/>'
    elif ticked:
        shown = "<w:t>\uf0fc</w:t>"
    run = f'<w:r><w:rPr><w:rFonts w:ascii="{font}"/></w:rPr>{shown}</w:r>'
    space, code = ("w", "00FC") if alone else ("w14", "fc")
    control = (
        '<w:sdt><w:sdtPr><w:tag w:val="a"/><w14:checkbox>'
        f'<w14:checked {space}:val="{int(ticked)}"/>'
        f'<w14:checkedState {space}:val="{code}"/>'
        f'<w14:uncheckedState {space}:val="2610"/></w14:checkbox></w:sdtPr>'
        "<w:sdtContent>{}</w:sdtContent></w:sdt>"
    )
    if alone:
        return control.format(f"<w:p>{run}</w:p>")
    return f"<w:p>{control.format(run)}</w:p>"


@pytest.mark.parametrize("alone", [True, False], ids=["alone", "in-a-line"])
@pytest.mark.parametrize(
    ("ticked", "wanted"),
    [(True, "\u2612"), (False, "\u2610")],
    ids=["tick", "untick"],
)
def test_never_takes_a_font_for_a_symbol_of_the_other_kind(
    alone: bool, ticked: bool, wanted: str
) -> None:
    """Checks that the box shows a box, and no letter or nothing."""
    body = _two_fonts_from_libreoffice(alone=alone, ticked=not ticked)

    root = _fill(body, ticked)

    assert not filled.find(root, ".//w:sym")
    assert filled.paragraphs(root) == [wanted]
    fonts = filled.find(root, ".//w:sdtContent//w:r/w:rPr/w:rFonts")[-1]
    assert fonts.get(filled.qualified("w:ascii")) == "MS Gothic"


@pytest.mark.parametrize("code", ["00FE", "F0FE"])
def test_shows_the_usual_box_for_a_symbol_of_an_unknown_font(
    code: str,
) -> None:
    """Checks a symbol font's code where no font can be known."""
    states = f'<w14:checkedState w:val="{code}"/>'

    root = _fill(_saved_by_libreoffice("0", "\u2610", states), ticked=True)

    assert filled.paragraphs(root) == ["\u2612"]


@pytest.mark.parametrize(
    ("states", "hint"),
    [
        (_states("00FE", "Wingdings"), None),
        (_states("0052", "Wingdings 2"), None),
        (_states("2612", "MS Gothic"), "eastAsia"),
        (_states("2714", "Segoe UI Symbol"), "eastAsia"),
    ],
    ids=["wingdings", "wingdings-2", "ms-gothic", "segoe-ui-symbol"],
)
def test_marks_only_a_text_symbol_as_east_asian(
    states: str, hint: str | None
) -> None:
    """Checks the hint, which only tells Word the font of a typed character."""
    root = _fill(_box(states=states), ticked=True)

    (fonts,) = filled.find(root, ".//w:sdtContent/w:r/w:rPr/w:rFonts")
    assert fonts.get(filled.qualified("w:hint")) == hint
