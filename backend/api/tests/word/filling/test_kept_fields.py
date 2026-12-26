"""Tests that filling leaves a field alone that comes back as it started."""

import documents
import filled
import hypothesis
from hypothesis import strategies as st
from lxml import etree
import pytest
import start_documents as built

from app import errors
from app.word import markup
from app.word.values import answers as answer_rules

_BOUND = '<w:dataBinding w:xpath="/a" w:storeItemID="x"/>'
_MIXED = (
    "<w:r><w:rPr><w:b/></w:rPr><w:t>North</w:t></w:r>"
    '<w:hyperlink w:anchor="x"><w:r><w:t>wind</w:t></w:r></w:hyperlink>'
    "<w:del><w:r><w:delText>old</w:delText></w:r></w:del>"
)
_VALUED = documents.docx(
    built.text(_MIXED, tag="name")
    + documents.control(
        documents.TEXT,
        documents.paragraph("a") + "<w:p/>",
        tag="lines",
    )
    + built.choice("Green", tag="colour")
    + built.date("15 Sep 2026", "2026-09-15", "d MMM yyyy", tag="day"),
    parts={
        "word/header1.xml": documents.part("hdr", built.text(built.run("Hi")))
    },
    links=(("header", "header1.xml"),),
)


def _controls(data: bytes, name: str = "word/document.xml") -> list[bytes]:
    root = filled.part(data, name)
    return [etree.tostring(node) for node in filled.find(root, ".//w:sdt")]


def _sent_back(source: bytes) -> bytes:
    return filled.fill(source, built.answers(built.scan(source)))


def test_every_start_sent_back_changes_no_part() -> None:
    """Checks each entry, byte for byte."""
    assert filled.entries(_sent_back(_VALUED)) == filled.entries(_VALUED)


def test_blank_fields_beside_kept_ones_are_the_only_change() -> None:
    """Checks each kept control beside a prompt and a marker."""
    source = documents.docx(
        built.text(_MIXED, tag="name")
        + built.text(built.run("Ask"), tag="ask", mark=built.SHOWING)
        + documents.paragraph("{{marker}}")
    )

    data = _sent_back(source)

    assert _controls(data)[0] == _controls(source)[0]
    assert filled.paragraphs(filled.part(data))[-2:] == ["", ""]


def test_a_kept_field_loses_only_its_link_to_stored_data() -> None:
    """Checks that stored data cannot replace the text on opening."""
    source = documents.docx(built.text(_MIXED, tag="name", mark=_BOUND))

    data = _sent_back(source)

    expected = filled.part(source)
    for node in filled.find(expected, ".//w:dataBinding"):
        markup.parent_of(node).remove(node)
    assert etree.tostring(filled.part(data)) == etree.tostring(expected)


def test_an_emptied_field_is_emptied() -> None:
    """Checks a blank answer for a field with a start."""
    data = filled.fill(_VALUED, {})

    assert not any(filled.paragraphs(filled.part(data)))


def test_a_changed_answer_takes_the_first_look() -> None:
    """Checks a new value for a field of mixed formatting."""
    source = documents.docx(built.text(_MIXED, tag="name"))

    data = filled.fill(source, {"name:name": "Apex"})

    root = filled.part(data)
    assert filled.paragraphs(root) == ["Apex"]
    assert len(filled.find(root, ".//w:r/w:rPr/w:b")) == 1


@pytest.mark.parametrize(
    ("start", "answer"),
    [("old", "old "), ("old ", "old"), ("old", " old"), (" old", "old")],
)
def test_an_answer_that_differs_by_a_space_at_an_end_is_used(
    start: str, answer: str
) -> None:
    """Checks that such a space is not taken for no change."""
    run = f'<w:r><w:t xml:space="preserve">{start}</w:t></w:r>'
    source = documents.docx(built.text(run, tag="name"))

    data = filled.fill(source, {"name:name": answer})

    assert filled.paragraphs(filled.part(data)) == [answer]


def test_a_start_is_kept_however_its_line_endings_are_sent() -> None:
    """Checks that a browser's line endings are not a change."""
    source = documents.docx(
        built.text("<w:r><w:t>a</w:t><w:br/><w:t>b</w:t></w:r>")
    )

    data = filled.fill(source, {"name:a": "a\r\nb"})

    assert filled.entries(data) == filled.entries(source)


def test_kept_text_does_not_count_towards_the_added_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that only written text counts."""
    monkeypatch.setattr(answer_rules, "MAX_ADDED_CHARACTERS", 10)
    source = documents.docx(
        built.text(built.run("a long value"))
        + built.date("15 September 2026", "2026-09-15", tag="day")
    )

    assert filled.entries(_sent_back(source)) == filled.entries(source)
    with pytest.raises(errors.RefusedError):
        filled.fill(source, {"name:a": "another long one"})


_VALUES = st.lists(
    st.sampled_from(["", " ", "Acme", "Red", "Green", "{{b}}"]),
    min_size=1,
    max_size=4,
)


@hypothesis.settings(
    max_examples=100,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)
@hypothesis.given(_VALUES, _VALUES)
def test_sending_starts_back_changes_no_valued_control(
    texts: list[str], colours: list[str]
) -> None:
    """Checks generated documents, and that a second filling is the same."""
    source = documents.docx(
        "".join(
            built.text(built.run(value), tag=f"t{number % 2}")
            for number, value in enumerate(texts)
        )
        + "".join(built.choice(value) for value in colours)
    )
    found = built.scan(source)
    started = {key for key, start in built.starts(found).items() if start}

    once = filled.fill(source, built.answers(found))

    for before, after in zip(_controls(source), _controls(once), strict=True):
        tag = before.split(b'w:tag w:val="')[1].split(b'"')[0].decode()
        if f"name:{tag}" in started:
            assert after == before
    again = built.scan(once)
    twice = filled.fill(once, built.answers(again))
    assert filled.entries(twice) == filled.entries(once)


def test_a_label_with_another_line_ending_is_kept() -> None:
    """Checks a start that reads differently once it is cleaned."""
    kind = documents.choices("dropDownList", ("a&#x2028;b", "v"))
    source = documents.docx(
        documents.control(
            kind, "<w:r><w:t>a</w:t><w:br/><w:t>b</w:t></w:r>", tag="a"
        )
    )
    found = built.scan(source)

    data = filled.fill(source, built.answers(found))

    assert built.starts(found) == {"name:a": "a\u2028b"}
    assert filled.entries(data) == filled.entries(source)


def test_a_changed_text_in_pieces_leaves_no_old_piece() -> None:
    """Checks a text element that holds a comment."""
    source = documents.docx(
        built.text("<w:r><w:t>Ac<!--x-->me</w:t></w:r>", tag="a")
    )

    data = filled.fill(source, {"name:a": "New"})

    assert filled.paragraphs(filled.part(data)) == ["New"]
    assert b">me<" not in filled.entries(data)["word/document.xml"]
    assert b"-->me" not in filled.entries(data)["word/document.xml"]
