"""Tests that a start leaves out nothing that its control shows."""

from collections.abc import Sequence

import documents
import hypothesis
from hypothesis import strategies as st
import pytest
import start_documents as built

_MATH = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
_EQUATION = f"<m:oMath {_MATH}><m:r><m:t>{{0}}</m:t></m:r></m:oMath>"
_EMBEDDED = "<w:contentPart/>"
_SPLIT = "<w:r><w:t>Ac<!--x-->me</w:t></w:r>"


def _control(content: str) -> str:
    return documents.control(documents.TEXT, content, tag="a")


def _scan(content: str) -> tuple[str, int]:
    found = built.scan(documents.docx(_control(content)))
    return built.starts(found)["name:a"], len(built.notices(found))


@pytest.mark.parametrize(
    "content",
    [
        documents.paragraph("where ") + _EQUATION.format("x"),
        documents.paragraph("where ") + _EMBEDDED,
        documents.paragraph("kept") + built.run("LOST"),
        _SPLIT,
        f"<w:p>{_SPLIT}</w:p>",
        "<w:tbl><w:tr><w:tc>"
        + documents.paragraph("a")
        + "</w:tc></w:tr></w:tbl>",
    ],
)
def test_what_is_not_known_starts_empty_with_a_notice(content: str) -> None:
    """Checks content beside paragraphs, and text in several pieces."""
    assert _scan(content) == ("", 1)


@pytest.mark.parametrize(
    "content",
    [
        "<w:tr><w:trPr/><w:tc><w:tcPr/>{0}</w:tc><w:tc>{1}</w:tc></w:tr>",
        "<w:tc>{0}{1}</w:tc>",
        '<w:bookmarkStart w:id="0" w:name="b"/>{0}<w:bookmarkEnd w:id="0"/>{1}',
        (
            "<w:sdt><w:sdtContent>{0}</w:sdtContent></w:sdt>"
            '<w:customXml w:element="x">{1}</w:customXml>'
        ),
    ],
)
def test_rows_cells_and_wrappers_are_read_through(content: str) -> None:
    """Checks what can stand around the paragraphs of a control."""
    body = content.format(
        documents.paragraph("one"), documents.paragraph("two")
    )

    assert _scan(body) == ("one\ntwo", 0)


# Each piece shows the word that takes its place.
_SHOWN = (
    "<w:p><w:r><w:t>{0}</w:t></w:r></w:p>",
    "<w:r><w:t>{0}</w:t></w:r>",
    _EQUATION,
    "<w:p><w:r><w:t>{0}<!--x-->{0}</w:t></w:r></w:p>",
    "<w:tc><w:p><w:r><w:t>{0}</w:t></w:r></w:p></w:tc>",
    (
        "<w:sdt><w:sdtContent><w:p><w:r><w:t>{0}</w:t></w:r></w:p>"
        "</w:sdtContent></w:sdt>"
    ),
    f"<w:p><w:r><w:t>{{0}}</w:t></w:r>{_EQUATION}</w:p>",
    "<w:contentPart/><w:p><w:r><w:t>{0}</w:t></w:r></w:p>",
)


@hypothesis.settings(max_examples=200, derandomize=True, deadline=None)
@hypothesis.given(st.lists(st.sampled_from(_SHOWN), min_size=1, max_size=4))
def test_nothing_shown_is_missing_without_a_notice(
    pieces: Sequence[str],
) -> None:
    """Checks random content, one word for each piece."""
    words = [f"word{number}" for number in range(len(pieces))]
    content = "".join(
        piece.format(word) for piece, word in zip(pieces, words, strict=True)
    )

    start, notices = _scan(content)

    if not notices:
        assert all(word in start for word in words), content
        assert "contentPart" not in content


@pytest.mark.parametrize(
    "mark",
    [
        f"customXml{change}Range{end}"
        for change in ("Ins", "Del", "MoveFrom", "MoveTo")
        for end in ("Start", "End")
    ],
)
def test_custom_xml_range_marks_leave_the_text(mark: str) -> None:
    """Checks marks that show nothing, in a paragraph and in a line."""
    marked = f'<w:{mark} w:id="1"/>' + built.run("Hello")

    assert _scan(marked) == ("Hello", 0)
    assert _scan(f"<w:p>{marked}</w:p>") == ("Hello", 0)
