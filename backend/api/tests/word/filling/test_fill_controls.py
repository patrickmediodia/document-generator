"""Tests writing answers into content controls."""

import documents
import filled
from lxml import etree
import pytest

from app.word import markup

PROMPT = (
    '<w:r><w:rPr><w:rStyle w:val="PlaceholderText"/><w:color w:val="808080"/>'
    "<w:i/></w:rPr><w:t>Click here</w:t></w:r>"
)


def _control(
    properties: str, content: str = documents.paragraph_run("old")
) -> str:
    return (
        f'<w:sdt><w:sdtPr><w:tag w:val="a"/>{properties}</w:sdtPr>'
        f"<w:sdtContent>{content}</w:sdtContent></w:sdt>"
    )


def _fill(body: str, answer: str | bool | None = None) -> etree._Element:
    answers = {} if answer is None else {"name:a": answer}
    return filled.part(filled.fill(documents.docx(body), answers))


def _properties(root: etree._Element) -> list[str]:
    (found,) = filled.find(root, ".//w:sdtPr")
    return [etree.QName(child).localname for child in found]


@pytest.mark.parametrize(
    ("body", "content"),
    [
        ("<w:p>" + _control("<w:text/>") + "</w:p>", ["r"]),
        (
            _control(
                "<w:text/>",
                '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
                "<w:r><w:t>old</w:t></w:r></w:p><w:p/>",
            ),
            ["p"],
        ),
        (
            "<w:tbl><w:tr>"
            + _control(
                "<w:text/>",
                "<w:tc><w:tcPr/>" + documents.paragraph("old") + "</w:tc>",
            )
            + "</w:tr></w:tbl>",
            ["tc"],
        ),
        (_control("<w:text/>", ""), ["p"]),
    ],
    ids=["in-a-line", "paragraph", "table-cell", "empty-block"],
)
def test_keeps_the_place_and_layout_of_a_control(
    body: str, content: list[str]
) -> None:
    """Checks each level that a control can be at."""
    root = _fill(body, "new")

    (held,) = filled.find(root, ".//w:sdtContent")
    assert [etree.QName(child).localname for child in held] == content
    assert filled.shown(held) == "new"
    assert len(filled.find(root, ".//w:jc")) == len(
        filled.find(etree.fromstring(documents.part("body", body)), ".//w:jc")
    )


@pytest.mark.parametrize(
    ("own", "expected"),
    [("<w:rPr><w:b/></w:rPr>", ["b"]), ("", ["i"])],
    ids=["own-settings", "prompt-without-style-and-color"],
)
def test_takes_the_prompt_away(own: str, expected: list[str]) -> None:
    """Checks the formatting of a control that shows its prompt."""
    body = _control(f"{own}<w:showingPlcHdr/><w:text/>", PROMPT)

    root = _fill(f"<w:p>{body}</w:p>", "new")

    assert "showingPlcHdr" not in _properties(root)
    (formatting,) = filled.find(root, ".//w:sdtContent/w:r/w:rPr")
    assert [etree.QName(child).localname for child in formatting] == expected


def test_keeps_the_formatting_of_replaced_text() -> None:
    """Checks a control that does not show a prompt."""
    body = _control(
        "<w:rPr><w:b/></w:rPr><w:text/>",
        "<w:r><w:rPr><w:u/></w:rPr><w:t>old</w:t></w:r>",
    )

    root = _fill(f"<w:p>{body}</w:p>", "new")

    assert filled.find(root, ".//w:sdtContent/w:r/w:rPr/w:u")


@pytest.mark.parametrize(
    "kind", ["<w:text/>", "<w:date/>", "<w:comboBox/>", ""]
)
def test_leaves_nothing_of_a_blank_answer(kind: str) -> None:
    """Checks that no prompt or old value stays."""
    body = _control(f"<w:showingPlcHdr/>{kind}", PROMPT)

    root = _fill(f"<w:p>{body}</w:p>")

    assert filled.paragraphs(root) == [""]
    assert "showingPlcHdr" not in _properties(root)


def test_keeps_bookmarks() -> None:
    """Checks that ranges around the content stay."""
    content = (
        '<w:bookmarkStart w:id="1" w:name="x"/>'
        '<w:r><w:t>old</w:t></w:r><w:bookmarkEnd w:id="1"/>'
    )

    root = _fill("<w:p>" + _control("<w:text/>", content) + "</w:p>", "new")

    assert filled.find(root, ".//w:sdtContent/w:bookmarkStart")
    assert filled.find(root, ".//w:sdtContent/w:bookmarkEnd")


@pytest.mark.parametrize(
    ("answer", "lines"), [("a", None), ("a\nb", "1")], ids=["one", "two"]
)
def test_lets_a_text_control_hold_line_breaks(
    answer: str, lines: str | None
) -> None:
    """Checks the setting for several lines."""
    root = _fill("<w:p>" + _control("<w:text/>") + "</w:p>", answer)

    (text,) = filled.find(root, ".//w:sdtPr/w:text")
    assert text.get(filled.qualified("w:multiLine")) == lines


@pytest.mark.parametrize("kind", ["<w:text/>", "<w14:checkbox/>"])
@pytest.mark.parametrize("word", ["w", "w15"], ids=["2007", "2013"])
def test_removes_the_data_binding(word: str, kind: str) -> None:
    """Checks that Word shows the answer and not a stored value."""
    held = documents.paragraph_run("\u2610" if "checkbox" in kind else "old")
    body = _control(f'<{word}:dataBinding w:xpath="/a"/>{kind}', held)

    root = _fill(f"<w:p>{body}</w:p>")

    assert "dataBinding" not in _properties(root)


@pytest.mark.parametrize("answer", [" new", "new "], ids=["before", "after"])
def test_marks_a_space_at_an_end_to_be_kept(answer: str) -> None:
    """Checks that Word does not drop it on opening."""
    root = _fill("<w:p>" + _control("<w:text/>") + "</w:p>", answer)

    (text,) = filled.find(root, ".//w:t")
    assert text.text == answer
    assert text.get("{http://www.w3.org/XML/1998/namespace}space") == "preserve"


@pytest.mark.parametrize(
    ("answer", "full", "shown"),
    [
        ("2026-04-04", "2026-04-04T00:00:00Z", "4 kwietnia 2026"),
        ("", None, ""),
    ],
)
def test_writes_a_date_and_what_the_picker_opens_on(
    answer: str, full: str | None, shown: str
) -> None:
    """Checks each place's own format and language."""
    body = _control(
        '<w:date w:fullDate="2001-01-01T00:00:00Z">'
        '<w:dateFormat w:val="d MMMM yyyy"/><w:lid w:val="pl-PL"/></w:date>'
    )
    other = _control('<w:date><w:dateFormat w:val="yyyy"/></w:date>')

    root = _fill(f"<w:p>{body}</w:p><w:p>{other}</w:p>", answer)

    assert filled.paragraphs(root) == [shown, answer[:4]]
    (date, _) = filled.find(root, ".//w:sdtPr/w:date")
    assert date.get(filled.qualified("w:fullDate")) == full


@pytest.mark.parametrize(
    ("answer", "last"), [("30 days", "30"), ("Never", None), ("", None)]
)
def test_writes_a_list_label_and_stores_its_value(
    answer: str, last: str | None
) -> None:
    """Checks the stored last value."""
    kind = (
        '<w:comboBox w:lastValue="old">'
        '<w:listItem w:displayText="30 days" w:value="30"/></w:comboBox>'
    )

    root = _fill("<w:p>" + _control(kind) + "</w:p>", answer)

    assert filled.paragraphs(root) == [answer]
    (combo,) = filled.find(root, ".//w:comboBox")
    assert combo.get(filled.qualified("w:lastValue")) == last


def test_numbers_unnamed_controls_around_a_text_box() -> None:
    """Checks that both forms of a text box get the same answer."""
    box = (
        "<w:txbxContent><w:p>"
        + documents.control(documents.TEXT)
        + "</w:p></w:txbxContent>"
    )
    body = (
        "<w:p>" + documents.control(documents.TEXT) + "</w:p>"
        "<w:p><w:r><mc:AlternateContent>"
        f'<mc:Choice Requires="wps">{box}</mc:Choice>'
        f"<mc:Fallback>{box}</mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
        "<w:p>" + documents.control(documents.TEXT) + "</w:p>"
    )
    answers: dict[str, str | bool] = {
        "control:1": "one",
        "control:2": "two",
        "control:3": "three",
    }

    data = filled.fill(documents.docx(body), answers)

    texts = filled.find(filled.part(data), ".//w:t")
    assert [text.text for text in texts] == ["one", "two", "two", "three"]


@pytest.mark.parametrize(
    "body",
    [
        _control('<w:lock w:val="contentLocked"/><w:text/>'),
        _control("<w:picture/>"),
        _control("", "<w:p/><w:p><w:r><w:t>old</w:t></w:r></w:p>"),
    ],
    ids=["locked", "unsupported", "badly-formed"],
)
def test_leaves_what_cannot_be_filled(body: str) -> None:
    """Checks locked and unsupported controls."""
    whole = body + documents.paragraph("{{b}}")

    root = _fill(whole)

    before = etree.fromstring(
        documents.part("document", f"<w:body>{body}</w:body>")
    )
    assert etree.tostring(filled.find(root, ".//w:sdt")[0]) == etree.tostring(
        filled.find(before, ".//w:sdt")[0]
    )


def test_empties_every_cell_of_a_control_around_a_row() -> None:
    """Checks that no old value stays in a further cell."""
    cells = "".join(
        f"<w:tc>{documents.paragraph(text)}</w:tc>" for text in ("old", "older")
    )
    control = _control("<w:text/>", f"<w:tr>{cells}</w:tr>")

    root = _fill(f"<w:tbl>{control}</w:tbl>", "new")

    assert filled.paragraphs(root) == ["new", ""]


# What a control holds when it has no text of its own.
EMPTY = ["", '<w:bookmarkStart w:id="0" w:name="b"/><w:bookmarkEnd w:id="0"/>']
# Controls that fill nothing and hold other controls.
PARENTS = ["<w:group/>", "", "<w:docPartObj/>"]


def _misplaced(root: etree._Element) -> list[str]:
    """Lists the runs, cells and rows that are not where Word allows them.

    Returns:
        One line for each.
    """
    expected = {"r": ("p",), "p": ("body", "tc", "hdr"), "tc": ("tr",)}
    wrong = []
    for name, parents in expected.items():
        for node in filled.find(root, f".//w:{name}"):
            parent = markup.parent_of(node)
            while etree.QName(parent).localname in (
                "sdt",
                "sdtContent",
                "customXml",
                "AlternateContent",
                "Choice",
                "Fallback",
            ):
                parent = markup.parent_of(parent)
            if etree.QName(parent).localname not in parents:
                wrong.append(f"{name} in {etree.QName(parent).localname}")
    return wrong


@pytest.mark.parametrize("content", EMPTY, ids=["nothing", "bookmarks"])
@pytest.mark.parametrize("parent", PARENTS, ids=["group", "rich", "gallery"])
@pytest.mark.parametrize("level", ["body", "cell", "header"])
def test_gives_a_nested_empty_block_control_a_paragraph(
    level: str, parent: str, content: str
) -> None:
    """Checks a control whose level its own parent does not say."""
    inner = _control("<w:text/>", content)
    outer = documents.control(parent, inner)
    name = "word/document.xml"
    parts = None
    links: tuple[tuple[str, str], ...] = ()
    body = outer
    if level == "cell":
        body = "<w:tbl><w:tr><w:tc>" + outer + "</w:tc></w:tr></w:tbl>"
    elif level == "header":
        name = "word/header1.xml"
        parts = {name: documents.part("hdr", outer)}
        links = (("header", "header1.xml"),)
        body = "<w:p/>"
    template = documents.docx(body, parts=parts, links=links)

    root = filled.part(filled.fill(template, {"name:a": "new"}), name)

    assert not _misplaced(root)
    assert filled.paragraphs(root)[0] == "new"


@pytest.mark.parametrize(
    "body",
    [
        "<w:tbl><w:tr>" + _control("<w:text/>", "") + "</w:tr></w:tbl>",
        "<w:tbl>" + _control("<w:text/>", "") + "</w:tbl>",
        "<w:tbl><w:tr>"
        + _control("<w:text/>", "<w:tc><w:tcPr/></w:tc>")
        + "</w:tr></w:tbl>",
        "<w:tbl>"
        + _control("<w:text/>", "<w:tr><w:tc><w:tcPr/></w:tc></w:tr>")
        + "</w:tbl>",
    ],
    ids=["no-cell", "no-row", "cell-without-text", "row-without-text"],
)
def test_gives_an_empty_row_or_cell_control_somewhere_to_write(
    body: str,
) -> None:
    """Checks a control around cells or rows that hold no paragraph."""
    root = _fill(body, "new")

    assert not _misplaced(root)
    assert filled.paragraphs(root) == ["new"]


@pytest.mark.parametrize(
    "between",
    [
        "",
        '<w:bookmarkStart w:id="0" w:name="b"/>',
        '<w:proofErr w:type="spellStart"/>',
        '<w:moveFromRangeStart w:id="0" w:name="m"/>',
        '<w:moveFromRangeEnd w:id="0"/>',
        '<w:moveToRangeStart w:id="0" w:name="m"/>',
        '<w:moveToRangeEnd w:id="0"/>',
    ],
    ids=[
        "next",
        "after-a-bookmark",
        "after-a-spelling-mark",
        "after-a-move-from-start",
        "after-a-move-from-end",
        "after-a-move-to-start",
        "after-a-move-to-end",
    ],
)
def test_ends_a_cell_with_a_paragraph_after_a_table(between: str) -> None:
    """Checks a control around a table in a cell, which Word needs."""
    table = (
        "<w:tbl><w:tr><w:tc>"
        + documents.paragraph("inner")
        + "</w:tc></w:tr></w:tbl>"
    )
    end = between + documents.paragraph("end")
    held = documents.paragraph("old") + table + end
    control = _control("<w:text/>", held)
    body = f"<w:tbl><w:tr><w:tc>{control}</w:tc></w:tr></w:tbl>"

    root = _fill(body, "new")

    (content,) = filled.find(root, ".//w:sdtContent")
    assert etree.QName(content[-1]).localname == "p"


@pytest.mark.parametrize("form", ["Choice", "Fallback"])
@pytest.mark.parametrize(
    "body",
    [
        "{}",
        "<w:tbl>{}</w:tbl>",
        "<w:tbl><w:tr>{}</w:tr></w:tbl>",
    ],
    ids=["between-paragraphs", "between-rows", "between-cells"],
)
def test_gives_an_empty_control_in_alternative_content_a_paragraph(
    body: str, form: str
) -> None:
    """Checks a control whose level the content around it does not say."""
    control = _control("<w:text/>", "")
    requires = ' Requires="w14"' if form == "Choice" else ""
    alternative = (
        f"<mc:AlternateContent><mc:{form}{requires}>{control}"
        f"</mc:{form}></mc:AlternateContent>"
    )

    root = _fill(body.format(alternative), "new")

    assert not _misplaced(root)
    assert filled.paragraphs(root) == ["new"]


def test_a_paragraph_inside_a_paragraph_is_emptied() -> None:
    """Checks content that Word does not write, but that is accepted."""
    # A paragraph after a table is cleared rather than removed.
    held = "<w:p/><w:tbl/><w:p><w:p/></w:p>"
    box = documents.control(documents.TEXT, held, tag="a")

    data = filled.fill(documents.docx(box), {"name:a": "answer"})

    assert filled.paragraphs(filled.part(data))[0] == "answer"


def test_stores_the_first_of_two_items_with_one_label() -> None:
    """Checks a list whose labels repeat."""
    kind = documents.choices("dropDownList", ("One", "1"), ("One", "2"))

    root = _fill("<w:p>" + _control(kind) + "</w:p>", "One")

    (dropdown,) = filled.find(root, ".//w:dropDownList")
    assert dropdown.get(filled.qualified("w:lastValue")) == "1"
