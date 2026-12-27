"""Tests how the copy for a PDF holds its symbols."""

import documents
import filled
import pytest

from app.word.filling import order
from app.word.filling import package
from app.word.filling import pdf_symbols

_MARKS = ("w", "em")
_BOLD = "<w:rPr><w:b/></w:rPr>"


def _copied(data: bytes, *, for_pdf: bool = True) -> bytes:
    nothing = order.Order(values={}, kinds={}, dates=[], for_pdf=for_pdf)
    return package.fill(data, nothing)


def _runs(body: str) -> list[tuple[str, str | None]]:
    data = _copied(documents.docx(body))
    runs = filled.find(filled.part(data), ".//w:r")
    return [
        (
            "".join(text.text or "" for text in filled.find(run, "w:t")),
            next(
                (
                    mark
                    for mark in _MARKS
                    if filled.find(run, f"w:rPr/w:{mark}")
                ),
                None,
            ),
        )
        for run in runs
    ]


def _run(content: str, properties: str = "") -> str:
    return f"<w:p><w:r>{properties}{content}</w:r></w:p>"


def _text(text: str) -> str:
    return f'<w:t xml:space="preserve">{text}</w:t>'


def test_each_symbol_gets_a_run() -> None:
    """Neighbors differ, or LibreOffice would join them."""
    assert _runs(_run(_text("Paid: \u2610\u2611 No"))) == [
        ("Paid: ", None),
        ("\u2610", "w"),
        ("\u2611", "em"),
        (" No", None),
    ]


@pytest.mark.parametrize(
    "symbol",
    [
        "\u2605\u2605\u2605",
        "\u2764\ufe0f",
        "\U0001f44d\U0001f3fd",
        "\U0001f469\u200d\U0001f4bb",
        "\U0001f1f3\U0001f1f1",
        "1\ufe0f\u20e3",
        "\u0964",
    ],
    ids=["repeated", "colored", "skin", "joined", "flag", "key", "full stop"],
)
def test_keeps_one_symbol_whole(symbol: str) -> None:
    """Checks what several characters draw together."""
    assert _runs(_run(_text(f"a{symbol}b"))) == [
        ("a", None),
        (symbol, "w"),
        ("b", None),
    ]


def test_keeps_the_look_and_what_else_a_run_holds() -> None:
    """Checks properties, a tab, a break and spaces."""
    before, after = _text("a \u2610"), _text(" b")
    content = f"{before}<w:tab/>{after}<w:br/>"

    root = filled.part(_copied(documents.docx(_run(content, _BOLD))))

    assert filled.paragraphs(root) == ["a \u2610\t b\n"]
    runs = filled.find(root, ".//w:r")
    assert len(runs) == 3
    assert all(filled.find(run, "w:rPr/w:b") for run in runs)


def test_leaves_a_run_without_symbols() -> None:
    """Checks letters, signs of writing and a letter in braille."""
    text = "Zażółć 5 € \u2013 „धन्यवाद” 谢谢。⠓"

    assert _runs(_run(_text(text))) == [(text, None)]


def test_changes_an_answer_and_a_header() -> None:
    """Checks text that was not in the template's body."""
    data = documents.docx(
        documents.paragraph("{{a}}"),
        parts={
            "word/header1.xml": documents.part(
                "hdr", documents.paragraph("\u2611 b")
            )
        },
        links=(("header", "header1.xml"),),
    )

    made = filled.fill(data, {"name:a": "\u2611 c"}, for_pdf=True)

    for name in ("word/document.xml", "word/header1.xml"):
        texts = filled.find(filled.part(made, name), ".//w:t")
        assert "\u2611" in [text.text for text in texts]


def test_a_symbol_element_is_not_east_asian() -> None:
    """LibreOffice would draw it with a font that lacks it."""
    fonts = '<w:rPr><w:rFonts w:ascii="Wingdings" w:hint="eastAsia"/></w:rPr>'
    symbol = '<w:sym w:font="Wingdings" w:char="F04A"/>'
    data = documents.docx(_run(symbol, fonts) + _run(_text("a"), fonts))

    root = filled.part(_copied(data))

    hint = filled.qualified("w:hint")
    found = filled.find(root, ".//w:rFonts")
    assert [node.get(hint) for node in found] == [None, "eastAsia"]


def _in_font(font: str) -> str:
    fonts = f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}"/>'
    return f"<w:rPr>{fonts}<w:b/></w:rPr>"


def _symbol(font: str, code: str) -> str:
    return f'<w:sym w:font="{font}" w:char="{code}"/>'


@pytest.mark.parametrize(
    ("font", "content", "shown"),
    [
        ("Wingdings", _symbol("Wingdings", "F0A8"), "\u2610"),
        ("Wingdings", _symbol("Wingdings", "00FE"), "\U0001f5f9"),
        ("Wingdings 2", _symbol("Wingdings 2", "F052"), "\u2611"),
        ("Wingdings", _text("\uf0a8"), "\u2610"),
    ],
    ids=["unticked", "short code", "second font", "typed"],
)
def test_a_known_symbol_becomes_an_ordinary_character(
    font: str, content: str, shown: str
) -> None:
    """LibreOffice would draw it with the font of the word beside it."""
    root = filled.part(_copied(documents.docx(_run(content, _in_font(font)))))

    assert filled.paragraphs(root) == [shown]
    assert not filled.find(root, ".//w:sym")
    assert not filled.find(root, ".//w:rFonts")
    assert filled.find(root, ".//w:b")


def test_keeps_the_font_for_what_else_a_run_holds() -> None:
    """A letter in Wingdings is a symbol too."""
    content = _symbol("Wingdings", "F0FE") + _text("J")

    root = filled.part(
        _copied(documents.docx(_run(content, _in_font("Wingdings"))))
    )

    assert filled.paragraphs(root) == ["\U0001f5f9J"]
    assert all(
        filled.find(run, "w:rPr/w:rFonts")
        for run in filled.find(root, ".//w:r")
    )


@pytest.mark.parametrize(
    ("font", "code"),
    [("Wingdings", "F04A"), ("Webdings", "F0FE"), ("Wingdings", "")],
    ids=["code", "font", "no code"],
)
def test_an_unknown_symbol_stays(font: str, code: str) -> None:
    """Checks what has no certain character."""
    data = documents.docx(_run(_symbol(font, code), _in_font(font)))

    assert filled.entries(_copied(data)) == filled.entries(data)


def test_the_word_document_stays_as_it_is() -> None:
    """Checks that only the copy for a PDF is changed."""
    data = documents.docx(
        _run(_text("\u2610 a \u2611"))
        + _run(_symbol("Wingdings", "F0FE"), _in_font("Wingdings"))
    )

    before = filled.entries(data)
    assert filled.entries(_copied(data, for_pdf=False)) == before


@pytest.mark.parametrize(
    "large",
    [
        '<w:rPr><w:rStyle w:val="{}"/></w:rPr>',
        "<w:rPr><w:b>{}</w:b></w:rPr>",
        "<w:rPr><w:b/>{}</w:rPr>",
    ],
    ids=["attribute", "text", "tail"],
)
def test_copies_no_more_than_it_may(
    monkeypatch: pytest.MonkeyPatch, large: str
) -> None:
    """Large properties beside many symbols would fill the memory."""
    monkeypatch.setattr(pdf_symbols, "_MOST_ADDED_CHARACTERS", 3_000)
    large = large.format("a" * 300)
    few = _run(_text("\u2610"), large)
    many = _run(_text("\u2610 \u2611 " * 10), large)

    runs = _runs(many + few)

    assert [text for text, _ in runs] == ["\u2610 \u2611 " * 10, "\u2610"]
    assert [name for _, name in runs] == [None, "w"]


def test_splits_no_more_than_it_may_in_a_paragraph() -> None:
    """LibreOffice reads the whole paragraph for each run."""
    many = _text("\u2610 \u2611 " * 300)

    runs = _runs(_run(many) + _run(_text("\u2610")))

    assert [mark for _, mark in runs] == [None, "w"]


def test_splits_no_more_than_it_may_in_a_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each run takes LibreOffice time, and it has 20 seconds."""
    monkeypatch.setattr(pdf_symbols, "_MOST_IN_DOCUMENT", 3)

    runs = _runs(_run(_text("\u2610")) * 5)

    assert [mark for _, mark in runs] == ["w", "em", "w", None, None]
