"""Tests what each text and list field starts with."""

import documents
import pytest
import start_documents as built

from app.word.fields import field_list

_UNSHOWABLE = "can't show"
_DIFFERING = "do not all say the same"
_NOT_AN_OPTION = "not one of its options"
_TOO_LONG = "too long"
_TOO_MUCH = "too much text"


def _start(body: str) -> tuple[str, list[str]]:
    found = built.scan(documents.docx(body))
    return built.starts(found)["name:a"], built.notices(found)


def _only_notice(body: str) -> str:
    start, notices = _start(body)
    assert not start
    assert len(notices) == 1, notices
    return notices[0]


@pytest.mark.parametrize(
    ("content", "start"),
    [
        (built.run("Northwind Studio"), "Northwind Studio"),
        (built.run(" 30 ") + built.run("days"), " 30 days"),
        (
            (
                "<w:r><w:t>a</w:t><w:br/><w:t>b</w:t><w:tab/><w:t>c</w:t>"
                "<w:cr/><w:noBreakHyphen/></w:r>"
            ),
            "a\nb\tc\n\u2011",
        ),
        ("<w:p><w:r><w:t>a</w:t></w:r></w:p><w:p/>", "a\n"),
        (
            (
                "<w:del><w:r><w:delText>old</w:delText></w:r></w:del>"
                "<w:ins><w:r><w:t>new</w:t></w:r></w:ins>"
                '<w:proofErr w:type="spellStart"/><w:hyperlink w:anchor="x">'
                "<w:r><w:t>!</w:t></w:r></w:hyperlink>"
            ),
            "new!",
        ),
        (built.run("Choose an item."), "Choose an item."),
    ],
)
def test_text_starts_with_what_the_control_shows(
    content: str, start: str
) -> None:
    """Checks the text, with line breaks and tabs."""
    assert _start(built.text(content)) == (start, [])


@pytest.mark.parametrize(
    "body",
    [
        built.text(built.run("Kliknij tutaj."), mark=built.SHOWING),
        built.text(
            built.run("Click here."), mark='<w:showingPlcHdr w:val="1"/>'
        ),
        built.text(built.run("   ")),
        built.text(""),
        documents.paragraph("{{a}}"),
    ],
)
def test_no_value_starts_empty_without_a_notice(body: str) -> None:
    """Checks prompts, spaces, empty controls and markers."""
    assert _start(body) == ("", [])


@pytest.mark.parametrize("value", ["0", "false", "off"])
def test_a_prompt_mark_that_is_off_leaves_a_value(value: str) -> None:
    """Checks that the mark is read, not only found."""
    mark = f'<w:showingPlcHdr w:val="{value}"/>'

    assert _start(built.text(built.run("Acme"), mark=mark)) == ("Acme", [])


@pytest.mark.parametrize(
    "content",
    [
        '<w:r><w:sym w:font="Wingdings" w:char="F0FC"/></w:r>',
        built.run("a") + '<w:r><w:footnoteReference w:id="1"/></w:r>',
        built.run("a") + '<w:r><w:br w:type="page"/></w:r>',
        built.run("a") + "<m:oMath><m:r><m:t>x</m:t></m:r></m:oMath>",
        built.run("Dear {{client}}"),
    ],
)
def test_what_the_form_cannot_show_starts_empty(content: str) -> None:
    """Checks each kind of content that a value would lose."""
    body = built.text(content).replace(
        "<m:oMath>",
        "<m:oMath xmlns:m="
        '"http://schemas.openxmlformats.org/officeDocument/2006/math">',
    )

    assert _UNSHOWABLE in _only_notice(body)


@pytest.mark.parametrize("element", ["dropDownList", "comboBox"])
def test_a_list_starts_with_the_shown_option(element: str) -> None:
    """Checks that the label is the start."""
    assert _start(built.choice("Green", element)) == ("Green", [])


def test_a_dropdown_that_shows_something_else_starts_empty() -> None:
    """Checks a shown text that is not an option."""
    assert _NOT_AN_OPTION in _only_notice(built.choice("Blue"))


def test_a_combo_box_starts_with_any_line() -> None:
    """Checks a typed value."""
    assert _start(built.choice("Blue", "comboBox")) == ("Blue", [])


def test_a_combo_box_with_a_line_break_starts_empty() -> None:
    """Checks that its input has one line."""
    body = built.choice("Blue", "comboBox").replace(
        "</w:t></w:r></w:sdtContent>",
        "</w:t><w:br/></w:r></w:sdtContent>",
    )

    assert _UNSHOWABLE in _only_notice(body)


def test_places_that_say_the_same_start_with_it() -> None:
    """Checks two controls of one name."""
    body = built.text(built.run("Acme")) * 2

    assert _start(body) == ("Acme", [])


@pytest.mark.parametrize(
    "other",
    [
        built.text(built.run("Apex")),
        built.text(built.run("Name"), mark=built.SHOWING),
        documents.paragraph("{{a}}"),
    ],
)
def test_places_that_differ_start_empty(other: str) -> None:
    """Checks a value beside another value, a prompt or a marker."""
    body = built.text(built.run("Acme")) + other

    for order in (body, other + built.text(built.run("Acme"))):
        assert _DIFFERING in _only_notice(order)


def test_a_start_of_the_longest_length_is_kept() -> None:
    """Checks the limit of one start."""
    longest = "a" * 10_000

    assert _start(built.text(built.run(longest))) == (longest, [])
    assert _TOO_LONG in _only_notice(built.text(built.run(longest + "a")))


def test_starts_stop_at_the_limit_of_one_template() -> None:
    """Checks that the starts of all fields together are limited."""
    body = "".join(
        built.text(built.run("a" * 10_000), tag=f"f{number}")
        for number in range(21)
    )

    found = built.scan(documents.docx(body))

    assert [len(start) for start in built.starts(found).values()] == (
        [10_000] * 20 + [0]
    )
    assert [_TOO_MUCH in notice for notice in built.notices(found)] == [True]


def test_notices_stay_within_their_limit() -> None:
    """Checks many fields that start empty."""
    body = "".join(
        built.choice("Blue", tag=f"f{number}") for number in range(60)
    )

    found = built.scan(documents.docx(body))

    assert len(found.notices) == field_list.MAX_NOTICES
