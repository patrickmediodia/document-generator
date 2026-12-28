"""Tests which fields and notices are found in a document."""

from collections.abc import Mapping
import typing

import documents
from lxml import etree
import pytest

from app import api_models
from app import errors
from app.word.fields import fields
from app.word.package import packages

Code = api_models.ErrorCode
Notice = api_models.NoticeCode


def _scan(data: bytes) -> fields.Scan:
    return fields.scan(packages.open_package(data))


def _fields(body: str) -> list[dict[str, object]]:
    return [field.model_dump() for field in _scan(documents.docx(body)).fields]


def _field(
    identifier: str,
    kind: str,
    label: str,
    occurrences: int = 1,
    **extra: object,
) -> dict[str, object]:
    return {
        "id": identifier,
        "type": kind,
        "label": label,
        "occurrences": occurrences,
        # A checkbox says whether its boxes differ, and the others what they
        # start with.
        **({"differs": False} if kind == "checkbox" else {"start": ""}),
        **extra,
    }


def test_finds_each_kind_of_control() -> None:
    """Checks text, date, dropdown, combo box and checkbox controls."""
    pairs = (("Red", "r"), ("Blue", "b"))
    body = "".join(
        f"<w:p>{control}</w:p>"
        for control in (
            documents.control(documents.TEXT, tag="client_name"),
            documents.control(documents.DATE, tag="due", title="Due date"),
            documents.control(
                documents.choices("dropDownList", *pairs), tag="colour"
            ),
            documents.control(
                documents.choices("comboBox", *pairs), tag="shade"
            ),
            documents.control(documents.CHECKBOX, tag="agreed"),
        )
    )
    options = [{"label": "Red", "value": "r"}, {"label": "Blue", "value": "b"}]

    assert _fields(body) == [
        _field("name:client name", "text", "Client name", start="shown"),
        _field("name:due", "date", "Due date", date_format="d MMMM yyyy"),
        _field(
            "name:colour",
            "choice",
            "Colour",
            allows_other=False,
            options=options,
        ),
        _field(
            "name:shade",
            "choice",
            "Shade",
            allows_other=True,
            start="shown",
            options=options,
        ),
        _field("name:agreed", "checkbox", "Agreed", checked=False),
    ]


def test_dates_without_a_format_have_none() -> None:
    """Checks a date control with no Word format."""
    body = documents.control("<w:date/>", tag="due")

    assert _fields(body) == [
        _field("name:due", "date", "Due", date_format=None)
    ]


def test_choices_leave_out_empty_items_and_the_prompt() -> None:
    """Checks which of the document's items are offered."""
    prompt = "Pick one."
    kind = (
        documents.choices(
            "dropDownList",
            (prompt, ""),
            ("", ""),
            ("One", "1"),
            (prompt, prompt),
        )
        + "<w:showingPlcHdr/>"
    )
    body = documents.control(
        kind, documents.paragraph_run(prompt), tag="number"
    ) + documents.control(
        '<w:dropDownList><w:listItem w:value="Only value"/></w:dropDownList>',
        tag="other",
    )

    assert [field["options"] for field in _fields(body)] == [
        [{"label": "One", "value": "1"}],
        [{"label": "Only value", "value": "Only value"}],
    ]


@pytest.mark.parametrize(
    ("prompt", "items", "offered"),
    [
        ("Choose an item.", (("One", "1"),), ["One"]),
        ("W\u00e4hlen Sie ein Element aus.", (("One", "1"),), ["One"]),
        # No other item shows its value, so the first is like the rest.
        ("Small", (("", "Large"),), ["Small", "Large"]),
        ("Small", (("One", "1"), ("", "Large")), ["Small", "One", "Large"]),
    ],
)
def test_choices_leave_out_the_entry_that_word_adds(
    prompt: str, items: tuple[tuple[str, str], ...], offered: list[str]
) -> None:
    """Checks a first item without display text, in a list filled before."""
    listed = "".join(
        f'<w:listItem w:value="{value}"/>'
        if not label
        else f'<w:listItem w:displayText="{label}" w:value="{value}"/>'
        for label, value in (("", prompt), *items)
    )
    body = documents.control(
        f"<w:comboBox>{listed}</w:comboBox>",
        documents.paragraph_run("Large"),
        tag="size",
    )

    [field] = _fields(body)

    assert isinstance(field["options"], list)
    assert [option["label"] for option in field["options"]] == offered


def test_finds_markers_split_across_runs() -> None:
    """Checks {{name}} text, including text Word has split."""
    body = documents.paragraph("Dear {{Client Name}},") + (
        "<w:p><w:r><w:t>{</w:t></w:r><w:proofErr/><w:r><w:t>{ci</w:t></w:r>"
        "<w:hyperlink><w:r><w:t>ty}</w:t></w:r></w:hyperlink><w:ins>"
        "<w:r><w:t>}</w:t></w:r></w:ins></w:p>"
    )

    assert _fields(body) == [
        _field("name:client name", "text", "Client Name"),
        _field("name:city", "text", "City"),
    ]


def test_repeated_names_give_one_field_with_a_count() -> None:
    """Checks matching that ignores case, spaces and underscores."""
    body = (
        documents.paragraph("{{Client Name}} and {{ client   name }}")
        + documents.control(documents.TEXT, tag="client_name")
        + documents.control(documents.TEXT, title="CLIENT NAME")
    )

    assert _fields(body) == [
        _field("name:client name", "text", "CLIENT NAME", 4)
    ]


def _textbox(tag: str) -> str:
    box = f"<w:txbxContent>{documents.paragraph(tag)}</w:txbxContent>"
    return f"<w:r><mc:AlternateContent><mc:Choice>{box}</mc:Choice>" + (
        f"<mc:Fallback><w:pict>{box}</w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )


def test_scans_every_part_in_order_of_first_appearance() -> None:
    """Checks the body, tables, text boxes, headers, footers and notes."""
    cell = documents.paragraph("{{in_table}}")
    body = (
        "<w:p>"
        + _textbox("{{in_box}}")
        + documents.paragraph_run("{{before_box}}")
        + "</w:p><w:tbl><w:tr><w:tc>"
        + cell
        + "</w:tc></w:tr></w:tbl>"
        + documents.paragraph("{{last_in_body}} {{in_box}}")
    )
    names = ("endnotes", "footnotes", "footer", "header")
    data = documents.docx(
        body,
        parts={
            f"word/{name}.xml": documents.part(
                "hdr", documents.paragraph(f"{{{{in_{name}}}}}")
            )
            for name in names
        },
        links=tuple((name, f"{name}.xml") for name in names),
    )

    found = _scan(data).fields

    assert [(f.root.id, f.root.occurrences) for f in found] == [
        ("name:in box", 2),
        ("name:before box", 1),
        ("name:in table", 1),
        ("name:last in body", 1),
        ("name:in header", 1),
        ("name:in footer", 1),
        ("name:in footnotes", 1),
        ("name:in endnotes", 1),
    ]


def test_ignores_deleted_and_moved_text() -> None:
    """Checks tracked changes."""
    run = documents.paragraph_run
    body = (
        "<w:p><w:del>"
        + run("{{deleted}}")
        + "</w:del><w:moveFrom>"
        + run("{{moved}}")
        + "</w:moveFrom><w:moveTo>"
        + run("{{kept}}")
        + "</w:moveTo></w:p>"
        + "<w:p><w:r><w:delText>{{gone}}</w:delText></w:r></w:p>"
        + documents.control(
            documents.TEXT,
            "<w:del>" + run("old") + "</w:del>",
            tag="deleted_control",
        )
        + documents.control(
            documents.TEXT,
            "<w:del>" + run("old") + "</w:del>" + run("new"),
            tag="edited_control",
        )
    )

    assert [field["id"] for field in _fields(body)] == [
        "name:kept",
        "name:edited control",
    ]


def test_numbers_controls_that_have_no_name() -> None:
    """Checks IDs and labels for controls with no tag or title."""
    body = (
        documents.control(documents.TEXT)
        + documents.control(documents.TEXT, tag="named")
        + "<w:p>"
        + _textbox("x")
        + documents.control(documents.DATE)
        + "</w:p>"
        + documents.control(documents.CHECKBOX, tag="x" * 101)
        + documents.control(documents.TEXT, tag="{{braces}}", title="Title_1")
    )

    assert [(field["id"], field["label"]) for field in _fields(body)] == [
        ("control:1", "Text 1"),
        ("name:named", "Named"),
        ("control:2", "Date 2"),
        ("control:3", "Checkbox 3"),
        ("name:title 1", "Title_1"),
    ]


def test_scanning_again_gives_the_same_fields() -> None:
    """Checks that IDs do not depend on anything but the file."""
    data = documents.docx(
        documents.control(documents.TEXT) + documents.paragraph("{{a}}")
    )

    assert _scan(data) == _scan(data)


def _result(body: str) -> tuple[list[str], list[tuple[str, str]]]:
    found = _scan(documents.docx(body))
    return (
        [field.root.id for field in found.fields],
        [(notice.code, notice.message) for notice in found.notices],
    )


def _codes(body: str) -> tuple[list[str], list[str]]:
    ids, notices = _result(body + documents.paragraph("{{ok}}"))
    return ids[:-1], [code for code, _ in notices]


@pytest.mark.parametrize(
    "body",
    [
        documents.paragraph("{{never closed"),
        documents.paragraph("never opened}}"),
        documents.paragraph("{{ }}"),
        documents.paragraph("{{_}}"),
        documents.paragraph("{{" + "n" * 101 + "}}"),
        documents.paragraph("{{a{b}}"),
        documents.paragraph("{{{three}}}"),
        "<w:p><w:r><w:t>{{a</w:t><w:tab/><w:t>b}}</w:t></w:r></w:p>",
        "<w:p><w:r><w:t>{{a</w:t><w:br/><w:t>b}}</w:t></w:r></w:p>",
        documents.paragraph("{{crosses") + documents.paragraph("paragraphs}}"),
        "<w:p>"
        + documents.paragraph_run("{{a")
        + documents.control(documents.TEXT, "", tag="")
        + documents.paragraph_run("b}}")
        + "</w:p>",
    ],
    ids=[
        "unclosed",
        "unopened",
        "empty",
        "underscores-only",
        "too-long",
        "brace-inside",
        "triple-braces",
        "tab",
        "line-break",
        "crosses-paragraphs",
        "control-inside",
    ],
)
def test_reports_malformed_markers(body: str) -> None:
    """Checks braces that do not make a marker."""
    ids, codes = _codes(body)

    assert not [identifier for identifier in ids if "name:" in identifier]
    assert set(codes) == {Notice.MALFORMED_MARKER}


def test_ignores_tab_stops_and_single_braces() -> None:
    """Checks text that looks like it might break a marker but does not."""
    body = (
        '<w:p><w:pPr><w:tabs><w:tab w:val="left"/></w:tabs></w:pPr>'
        "<w:r><w:t>{{a</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>b}} {x}"
        "</w:t></w:r></w:p>"
    )

    assert _codes(body) == (["name:ab"], [])


def test_accepts_names_of_one_hundred_characters() -> None:
    """Checks the longest name."""
    ids, codes = _codes(documents.paragraph("{{" + "n" * 100 + "}}"))

    assert (len(ids), codes) == (1, [])


def test_notices_quote_little_and_stop_at_fifty() -> None:
    """Checks the bounds on notices."""
    body = "".join(
        documents.paragraph(f"{{{{{n} " + "x" * 200) for n in range(60)
    ) + documents.paragraph("{{ok}}")

    _, notices = _result(body)

    assert len(notices) == 50
    assert all(len(message) < 220 for _, message in notices)
    assert "x" * 61 not in notices[0][1]
    assert "{{0 xxx" in notices[0][1]


_TWO = documents.paragraph("one") + documents.paragraph("two")


@pytest.mark.parametrize(
    "body",
    [
        documents.control("<w:picture/>", tag="Logo"),
        documents.control(
            "<w15:repeatingSection/>",
            documents.control(documents.TEXT, tag="row"),
            tag="Logo",
        ),
        documents.control(documents.choices("dropDownList"), tag="Logo"),
        documents.control(content=_TWO, tag="Logo"),
        documents.control(
            content="<w:tbl><w:tr><w:tc><w:p/></w:tc></w:tr></w:tbl>",
            tag="Logo",
        ),
        documents.control(
            content="<w:p><w:r><w:drawing/></w:r></w:p>", tag="Logo"
        ),
    ],
    ids=[
        "picture",
        "repeating-section",
        "empty-dropdown",
        "two-paragraphs",
        "table",
        "image",
    ],
)
def test_reports_controls_that_cannot_be_filled(body: str) -> None:
    """Checks each unsupported control."""
    ids, notices = _result(body + documents.paragraph("{{ok}}"))

    assert ids == ["name:ok"]
    assert [code for code, _ in notices] == [Notice.UNSUPPORTED_CONTROL]
    assert "Logo" in notices[0][1]


_BOX = '<w:r><w:t xml:space="preserve">\u2610 </w:t></w:r>'
_WORDS = "<w:r><w:t>I agree</w:t></w:r>"
_MATH = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


@pytest.mark.parametrize(
    "content",
    [
        "<w:r><w:t>\u2610 I agree to the terms</w:t></w:r>",
        _BOX + _WORDS,
        '<w:r><w:sym w:font="Wingdings" w:char="F06F"/></w:r>' + _WORDS,
        f"<w:p>{_BOX}</w:p><w:p>{_WORDS}</w:p>",
        f"<w:p>{_BOX}</w:p><w:tbl><w:tr><w:tc><w:p/></w:tc></w:tr></w:tbl>",
        _BOX + "<w:r><w:drawing/></w:r>",
        _BOX + '<w:r><w:footnoteReference w:id="1"/></w:r>',
        _BOX + f"<m:oMath {_MATH}><m:r><m:t>x</m:t></m:r></m:oMath>",
    ],
    ids=[
        "one-run",
        "two-runs",
        "symbol-element",
        "second-paragraph",
        "table",
        "picture",
        "footnote",
        "equation",
    ],
)
def test_reports_check_boxes_that_hold_more_than_their_symbol(
    content: str,
) -> None:
    """Checks that no box is offered whose filling would delete something."""
    box = documents.control(documents.CHECKBOX, content, tag="Terms")

    ids, notices = _result(box + documents.paragraph("{{ok}}"))

    assert ids == ["name:ok"]
    assert [code for code, _ in notices] == [Notice.UNSUPPORTED_CONTROL]
    assert "check box" in notices[0][1]
    assert "Terms" in notices[0][1]


@pytest.mark.parametrize(
    "content",
    [
        _BOX,
        f"<w:p>{_BOX}</w:p>",
        f"<w:tc><w:p>{_BOX}</w:p></w:tc>",
        "",
        _BOX + "<w:del><w:r><w:delText>old words</w:delText></w:r></w:del>",
        _BOX + "<w:del><w:r><w:t>old words</w:t></w:r></w:del>",
        # A variation selector, a zero-width space and a direction mark.
        "<w:r><w:t>\u2611\ufe0f\u200b\u200f</w:t></w:r>",
    ],
    ids=[
        "space",
        "block",
        "cell",
        "empty",
        "deleted-text",
        "deleted-run",
        "invisible",
    ],
)
def test_a_check_box_that_holds_only_its_symbol_is_a_field(
    content: str,
) -> None:
    """Checks the boxes that lose no words."""
    box = documents.control(documents.CHECKBOX, content, tag="Terms")

    assert _codes(box) == (["name:terms"], [])


@pytest.mark.parametrize(
    "content",
    [
        "<w:tc><w:del><w:p/></w:del></w:tc>",
        "<w:tc><w:del><w:p/></w:del><w:p/></w:tc>",
    ],
    ids=["only", "before-another"],
)
def test_a_cell_control_with_a_deleted_paragraph_is_no_field(
    content: str,
) -> None:
    """Checks that no answer goes where it would not be seen."""
    cell = documents.control(documents.TEXT, content, tag="cell")
    body = f"<w:tbl><w:tr>{cell}</w:tr></w:tbl>"

    assert _codes(body) == ([], [])


def test_a_date_format_that_is_too_long_is_not_published() -> None:
    """Checks that a format cannot make the answer large."""
    date = f'<w:date><w:dateFormat w:val="{"d" * 101}"/></w:date>'
    scan = fields.scan(
        packages.open_package(
            documents.docx(documents.control(date, tag="day"))
        )
    )

    [field] = scan.fields
    assert isinstance(field.root, api_models.DateField)
    assert field.root.date_format is None


def test_rich_text_of_one_plain_paragraph_is_a_text_field() -> None:
    """Checks rich text controls, inline and around a paragraph."""
    body = documents.control(tag="inline") + documents.control(
        "<w:richText/>", documents.paragraph("one"), tag="block"
    )

    assert _codes(body) == (["name:inline", "name:block"], [])


def test_rich_text_holding_markers_or_controls_gives_those() -> None:
    """Checks rich text used as a container."""
    body = documents.control(
        content=documents.paragraph("{{a}}") + _TWO, tag="outer"
    ) + documents.control(
        content=documents.control(documents.TEXT, tag="b"), tag="other"
    )

    assert _codes(body) == (["name:a", "name:b"], [])


def test_empty_combo_box_still_takes_any_value() -> None:
    """Checks a combo box with no items."""
    body = documents.control(documents.choices("comboBox"), tag="any")

    assert _codes(body) == (["name:any"], [])


@pytest.mark.parametrize("lock", ["contentLocked", "sdtContentLocked"])
def test_leaves_out_controls_with_locked_contents(lock: str) -> None:
    """Checks the author's content lock."""
    body = documents.control(documents.TEXT, tag="Fixed", lock=lock)

    assert _codes(body) == ([], [Notice.LOCKED_CONTENT])


def test_controls_locked_only_against_deletion_are_fields() -> None:
    """Checks that sdtLocked does not fix the contents."""
    body = documents.control(documents.TEXT, tag="a", lock="sdtLocked")

    assert _codes(body) == (["name:a"], [])


def test_leaves_out_markers_and_controls_inside_locked_content() -> None:
    """Checks content inside a locked container."""
    body = documents.control(
        content=documents.paragraph("{{fixed}}")
        + documents.control(documents.TEXT, tag="inner"),
        lock="contentLocked",
    )

    ids, notices = _result(body + documents.paragraph("{{ok}}"))

    assert ids == ["name:ok"]
    assert [code for code, _ in notices] == [Notice.LOCKED_CONTENT] * 2


def test_controls_inside_a_group_keep_their_own_locks() -> None:
    """Checks that a group fixes its own text but not its controls."""
    content = (
        documents.paragraph("{{fixed}}")
        + "<w:p>"
        + documents.control(documents.TEXT, tag="open")
        + documents.control(documents.TEXT, tag="shut", lock="contentLocked")
        + "</w:p>"
    )
    group = documents.control("<w:group/>", content)
    inline = (
        "<w:p>"
        + documents.paragraph_run("{{free}} ")
        + documents.control("<w:group/>", documents.paragraph_run("{{in}}"))
        + "</w:p>"
    )

    assert _codes(group + inline) == (
        ["name:open", "name:free"],
        [Notice.LOCKED_CONTENT] * 3,
    )


def _refusal(body: str) -> errors.RefusedError:
    with pytest.raises(errors.RefusedError) as caught:
        _scan(documents.docx(body))
    return caught.value


def _dropdown(*items: str, element: str = "dropDownList") -> str:
    return documents.control(
        documents.choices(element, *((item, item) for item in items)),
        tag="pick_one",
    )


@pytest.mark.parametrize(
    "body",
    [
        documents.paragraph("{{pick one}}")
        + documents.control(documents.DATE, tag="Pick one"),
        _dropdown("a", "b") + _dropdown("a", "c"),
        _dropdown("a") + _dropdown("a", "b"),
    ],
    ids=["types", "items", "fewer-items"],
)
def test_refuses_one_name_used_two_ways(body: str) -> None:
    """Checks conflicting types and list items."""
    refusal = _refusal(body)

    assert refusal.code == Code.FIELD_CONFLICT
    assert "ick one\u201d" in refusal.message
    assert "In Word" in refusal.message
    assert "Developer, then Properties" in refusal.message
    assert "change both its Title and Tag" in refusal.message
    assert "tick it under Customize Ribbon" in refusal.message


def test_merges_places_that_only_differ_in_detail() -> None:
    """Checks item order, combo boxes and date formats."""
    dates = documents.control(documents.DATE, tag="due") + documents.control(
        "<w:date/>", tag="due"
    )
    combo = _dropdown("b", "a", element="comboBox")

    found = _fields(dates + _dropdown("a", "b") + combo)

    assert [
        (f["occurrences"], f.get("date_format"), f.get("allows_other"))
        for f in found
    ] == [(2, "d MMMM yyyy", None), (2, None, False)]
    assert found[1]["options"] == [
        {"label": "a", "value": "a"},
        {"label": "b", "value": "b"},
    ]


def test_orders_and_labels_a_field_by_its_first_place() -> None:
    """Checks a name that a marker and, after another field, a control use."""
    controls = documents.control(documents.TEXT, tag="b") + documents.control(
        documents.TEXT, tag="First_Name"
    )

    found = _fields(
        "<w:p><w:r><w:t>{{first name}}</w:t></w:r>" + controls + "</w:p>"
    )

    assert [(f["id"], f["label"]) for f in found] == [
        ("name:first name", "First name"),
        ("name:b", "B"),
    ]


def test_refuses_more_than_five_hundred_fields() -> None:
    """Checks the field limit and that it is inclusive."""
    markers = [documents.paragraph(f"{{{{f{n}}}}}") for n in range(501)]

    assert len(_fields("".join(markers[:500]))) == 500
    assert _refusal("".join(markers)).code == Code.CONTENTS_TOO_LARGE


def test_refuses_documents_without_fields() -> None:
    """Checks the advice on adding a field."""
    refusal = _refusal(documents.paragraph("No fields here."))

    assert refusal.code == Code.NO_FIELDS
    assert "{{" in refusal.message
    assert "content control" in refusal.message


def test_says_what_was_left_out_of_a_document_without_fields() -> None:
    """Checks that the refusal mentions each kind of problem once."""
    body = (
        documents.control(documents.TEXT, tag="a", lock="contentLocked")
        + documents.control("<w:picture/>", tag="b")
        + documents.control("<w:picture/>", tag="c")
        + documents.paragraph("{{broken")
    )

    message = _refusal(body).message

    for part in ("locked", "cannot be filled", "badly formed"):
        assert message.count(part) == 1


def test_handles_the_deepest_document_the_parser_accepts() -> None:
    """Checks that nesting cannot exhaust the stack."""
    deepest = 250
    nested = "<w:sdt><w:sdtContent>" * (deepest // 2) + documents.paragraph(
        "{{deep}}"
    )
    body = nested + "</w:sdtContent></w:sdt>" * (deepest // 2)

    assert [field["id"] for field in _fields(body)] == ["name:deep"]
    assert _codes("<w:p>" * deepest + "</w:p>" * deepest) == ([], [])


def test_leaves_out_what_a_locked_gallery_control_holds() -> None:
    """Checks the lock of a control that only wraps other content."""
    body = documents.control(
        "<w:docPartObj/>",
        documents.paragraph("{{fixed}}")
        + documents.control(documents.TEXT, tag="inner"),
        lock="sdtContentLocked",
    )

    assert _codes(body) == ([], [Notice.LOCKED_CONTENT] * 2)


def test_offers_no_field_for_an_unlocked_gallery_control() -> None:
    """Checks that a control that only wraps content is not a field."""
    body = documents.control(
        "<w:docPartObj/>", documents.paragraph("Contents"), tag="contents"
    ) + documents.paragraph("{{a}}")

    assert _codes(body) == (["name:a"], [])


def test_a_part_linked_more_than_once_counts_once() -> None:
    """Checks repeated relationships to one part."""
    data = documents.docx(
        parts={
            "word/header1.xml": documents.part(
                "hdr", documents.paragraph("{{a}}")
            )
        },
        links=(
            ("header", "header1.xml"),
            ("header", "header1.xml"),
            ("header", "/word/HEADER1.xml"),
            ("footer", "header1.xml"),
            ("footer", "document.xml"),
        ),
    )

    assert [field.root.occurrences for field in _scan(data).fields] == [1]


class _Counting(etree.ElementBase):
    """An element that records the searches made from it."""

    searches: typing.ClassVar[list[tuple[str, str]]] = []

    def find(
        self,
        path: str | etree.QName,
        namespaces: (
            Mapping[None, str]
            | Mapping[str, str]
            | Mapping[str | None, str]
            | None
        ) = None,
    ) -> typing.Self | None:
        """Records the search, then makes it.

        Returns:
            The first match.
        """
        self.searches.append((str(self.tag), str(path)))
        return super().find(path, namespaces)


def _counted(body: str) -> list[etree._Element]:
    parser = etree.XMLParser()
    parser.set_element_class_lookup(
        etree.ElementDefaultClassLookup(element=_Counting)
    )
    _Counting.searches.clear()
    return [etree.fromstring(documents.part("document", body), parser)]


def test_looks_once_for_the_form_a_parent_holds() -> None:
    """Checks many fallbacks beside each other."""
    body = (
        documents.paragraph("{{a}}")
        + "<mc:AlternateContent>"
        + "<mc:Fallback/>" * 100
        + "</mc:AlternateContent>"
    )

    fields.scan(_counted(body))

    choice = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
    assert [path for _, path in _Counting.searches].count(
        f"{choice}Choice"
    ) == 1


def test_counts_each_removed_run_once() -> None:
    """Checks deletions inside deletions beside text that is still there."""
    run = documents.paragraph_run
    removed = "<w:del><w:moveFrom>" + run("old") + "</w:moveFrom></w:del>"
    body = documents.control(
        documents.TEXT, removed + run("new"), tag="kept"
    ) + documents.control(documents.TEXT, removed, tag="gone")

    assert [field["id"] for field in _fields(body)] == ["name:kept"]


def test_a_tag_of_underscores_leaves_the_title_in_use() -> None:
    """Checks a tag that cannot be matched by."""
    body = documents.control(documents.TEXT, tag="__", title="Full name")

    assert [(f["id"], f["label"]) for f in _fields(body)] == [
        ("name:full name", "Full name")
    ]


def test_keeps_a_non_breaking_hyphen_in_a_marker() -> None:
    """Checks the hyphen that Word saves as an element."""
    body = (
        "<w:p><w:r><w:t>{{co</w:t><w:noBreakHyphen/><w:t>name}}</w:t>"
        "</w:r></w:p>" + documents.paragraph("{{co-name}}")
    )

    assert _fields(body) == [_field("name:co-name", "text", "Co-name", 2)]
