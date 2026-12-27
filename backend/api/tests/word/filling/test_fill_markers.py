"""Tests writing answers over `{{name}}` markers."""

import documents
import filled
import pytest


def _fill(body: str, **answers: str) -> list[str]:
    content = documents.docx(body)
    named: dict[str, str | bool] = {
        f"name:{key}": value for key, value in answers.items()
    }
    return filled.paragraphs(filled.part(filled.fill(content, named)))


@pytest.mark.parametrize(
    "runs",
    [
        ["Dear {{name}}, hello"],
        ["Dear {{", "na", "me}}, hello"],
        ["Dear {", "{name}", "}, hello"],
    ],
)
def test_replaces_a_marker_split_across_runs(runs: list[str]) -> None:
    """Checks that the text around a marker stays."""
    body = documents.paragraph(*runs)

    assert _fill(body, name="Ann") == ["Dear Ann, hello"]


def test_takes_the_formatting_of_the_first_character() -> None:
    """Checks which run gets the answer."""
    body = (
        "<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>a {{</w:t></w:r>"
        "<w:r><w:rPr><w:i/></w:rPr><w:t>name}} c</w:t></w:r></w:p>"
    )
    data = filled.fill(documents.docx(body), {"name:name": "Ann"})

    runs = filled.find(filled.part(data), ".//w:r")

    assert [filled.shown(run) for run in runs] == ["a Ann", " c"]
    assert filled.find(runs[0], "w:rPr/w:b")


def test_counts_tabs_breaks_and_hyphens_as_one_character_each() -> None:
    """Checks a marker after and around characters saved as elements."""
    body = (
        "<w:p><w:r><w:tab/><w:t>a</w:t><w:br/><w:t>{{first</w:t>"
        "<w:noBreakHyphen/><w:t>name}} z</w:t><w:tab/></w:r></w:p>"
    )
    data = filled.fill(documents.docx(body), {"name:first-name": "Ann"})

    assert filled.paragraphs(filled.part(data)) == ["\ta\nAnn z\t"]
    assert not filled.find(filled.part(data), ".//w:noBreakHyphen")


def test_replaces_many_markers_in_one_run() -> None:
    """Checks several markers and a repeated one."""
    body = documents.paragraph("{{a}}{{b}} and {{a}}.")

    assert _fill(body, a="1", b="2") == ["12 and 1."]


def test_writes_an_answer_that_holds_a_marker_as_text() -> None:
    """Checks that answers are not read for markers."""
    body = documents.paragraph("{{a}} {{b}}")

    assert _fill(body, a="{{b}}", b="x") == ["{{b}} x"]


def test_leaves_nothing_of_a_blank_answer() -> None:
    """Checks a missing answer."""
    assert _fill(documents.paragraph("a {{name}} b")) == ["a  b"]


def test_writes_line_breaks_tabs_and_markup_as_typed() -> None:
    """Checks characters that need care."""
    body = documents.paragraph("{{name}}")
    answer = "a\r\nb\t<&> \U0001f600\x00"

    assert _fill(body, name=answer) == ["a\nb\t<&> \U0001f600"]


def test_fills_both_forms_of_a_text_box_and_every_part() -> None:
    """Checks a text box, a table, a header and a footnote."""
    box = "<w:txbxContent>" + documents.paragraph("{{a}}") + "</w:txbxContent>"
    body = (
        "<w:p><w:r><mc:AlternateContent>"
        f'<mc:Choice Requires="wps">{box}</mc:Choice>'
        f"<mc:Fallback>{box}</mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
        "<w:tbl><w:tr><w:tc>"
        + documents.paragraph("{{a}}")
        + "</w:tc></w:tr></w:tbl>"
    )
    content = documents.docx(
        body,
        parts={
            "word/header1.xml": documents.part(
                "hdr", documents.paragraph("{{a}}")
            ),
            "word/footnotes.xml": documents.part(
                "footnotes",
                "<w:footnote>" + documents.paragraph("{{a}}") + "</w:footnote>",
            ),
        },
        links=(("header", "header1.xml"), ("footnotes", "footnotes.xml")),
    )

    data = filled.fill(content, {"name:a": "x"})

    for name, count in (
        ("word/document.xml", 3),
        ("word/header1.xml", 1),
        ("word/footnotes.xml", 1),
    ):
        texts = filled.find(filled.part(data, name), ".//w:t")
        assert [text.text for text in texts] == ["x"] * count, name


def test_leaves_locked_markers_as_they_are() -> None:
    """Checks locked content."""
    locked = documents.control(
        content=documents.paragraph_run("{{a}}"), lock="contentLocked"
    )
    body = f"<w:p>{locked}</w:p>" + documents.paragraph("{{a}}")

    assert _fill(body, a="x") == ["{{a}}", "x"]


@pytest.mark.parametrize(
    ("other", "kept"),
    [
        (documents.control(documents.DATE, tag="a"), "shown"),
        (documents.control(documents.CHECKBOX, tag="a"), "\u2610"),
    ],
    ids=["date", "checkbox"],
)
def test_leaves_a_second_form_of_another_kind(other: str, kept: str) -> None:
    """Checks a text box whose forms do not say the same."""
    first = documents.control(documents.TEXT, tag="a")
    body = (
        "<w:p><w:r><mc:AlternateContent>"
        '<mc:Choice Requires="wps"><w:txbxContent>'
        f"<w:p>{first}</w:p></w:txbxContent></mc:Choice>"
        "<mc:Fallback><w:txbxContent>"
        f"<w:p>{other}</w:p></w:txbxContent></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )

    data = filled.fill(documents.docx(body), {"name:a": "Ann"})

    texts = filled.find(filled.part(data), ".//w:t")
    assert [text.text for text in texts] == ["Ann", kept]


def _texts(data: bytes) -> str:
    """Joins the text of every text element, with the spaces that are kept.

    Returns:
        The text.
    """
    found = filled.find(filled.part(data), ".//w:t")
    return "".join(text.text or "" for text in found)


@pytest.mark.parametrize(
    ("runs", "shown"),
    [
        ("<w:r><w:t>{{name}} </w:t></w:r><w:r><w:t>end</w:t></w:r>", "Annend"),
        ("<w:r><w:t> {{name}}</w:t></w:r>", "Ann"),
        ("<w:r><w:t>\n  {{name}}, hi\t </w:t></w:r>", "Ann, hi"),
        ("<w:r><w:t>{{na</w:t></w:r><w:r><w:t>me}} </w:t></w:r>", "Ann"),
        ("<w:r><w:t> {{name}} </w:t><w:noBreakHyphen/></w:r>", "Ann"),
    ],
    ids=["after", "before", "both", "split", "beside-an-element"],
)
def test_keeps_an_unseen_space_unseen(runs: str, shown: str) -> None:
    """Checks outer spaces of a text that Word does not keep."""
    content = documents.docx(f"<w:p>{runs}</w:p>")

    data = filled.fill(content, {"name:name": "Ann"})

    assert _texts(data) == shown


@pytest.mark.parametrize("answer", ["Ann", "Ann\nLee"])
def test_keeps_a_space_that_an_outer_element_preserves(answer: str) -> None:
    """Checks the mark on an element around the text."""
    body = '<w:p xml:space="preserve"><w:r><w:t> {{name}} </w:t></w:r></w:p>'

    data = filled.fill(documents.docx(body), {"name:name": answer})

    assert _texts(data) == " " + answer.replace("\n", "") + " "


def test_keeps_the_spaces_of_an_answer() -> None:
    """Checks an answer's own spaces where the template's are unseen."""
    body = "<w:p><w:r><w:t> {{name}} </w:t></w:r></w:p>"

    data = filled.fill(documents.docx(body), {"name:name": " Ann "})

    assert _texts(data) == " Ann "
