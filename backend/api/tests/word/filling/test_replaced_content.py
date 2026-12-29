"""Tests that a changed answer replaces everything that a control shows."""

import documents
import filled
from lxml import etree
import pytest
import start_documents as built

_MATH = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
_EQUATION = f"<m:oMath {_MATH}><m:r><m:t>LOST</m:t></m:r></m:oMath>"
_MARK = '<w:bookmarkStart w:id="1" w:name="b"/>'
_END = '<w:bookmarkEnd w:id="1"/>'
_OLD = documents.paragraph("old")
_HERE = documents.paragraph("here")
_GONE = documents.paragraph("gone")
_LOST = built.run("LOST")
_RUN = built.run("old")


def _control(content: str) -> bytes:
    return documents.docx(documents.control(documents.TEXT, content, tag="a"))


def _shown(data: bytes) -> str:
    body = filled.part(data)
    return "".join(str(text) for text in body.itertext())


def _count(data: bytes, name: str) -> int:
    return len(filled.find(filled.part(data), f".//w:{name}"))


@pytest.mark.parametrize(
    "content",
    [
        _OLD + _EQUATION,
        _LOST + _OLD,
        _OLD + "<w:contentPart/>",
        f"<w:tc>{_OLD}{_EQUATION}</w:tc>",
        _OLD + f"<w:ins>{_LOST}</w:ins>",
        f"<w:p>{_EQUATION}{_RUN}</w:p>",
    ],
)
def test_a_changed_answer_leaves_nothing_old(content: str) -> None:
    """Checks content beside and inside paragraphs."""
    data = filled.fill(_control(content), {"name:a": "NEW"})

    assert _shown(data) == "NEW"
    assert not filled.find(filled.part(data), ".//w:contentPart")


@pytest.mark.parametrize(
    "content",
    [
        (
            f'<w:p><w:hyperlink w:anchor="x">{_MARK}{_RUN}'
            f"</w:hyperlink></w:p>{_END}"
        ),
        _OLD + f"<w:p>{_MARK}{_RUN}</w:p>{_END}",
        f"{_MARK}<w:smartTag>{_RUN}{_END}</w:smartTag>",
    ],
)
def test_marks_stay_in_pairs(content: str) -> None:
    """Checks a bookmark that starts or ends inside what is removed."""
    data = filled.fill(_control(content), {"name:a": "NEW"})

    assert _shown(data) == "NEW"
    assert (_count(data, "bookmarkStart"), _count(data, "bookmarkEnd")) == (
        1,
        1,
    )


def test_a_deleted_row_is_not_read_or_written() -> None:
    """Checks a row that tracked changes removed."""
    deleted = (
        '<w:tr><w:trPr><w:del w:id="2" w:author="a"/></w:trPr>'
        f"<w:tc>{_GONE}</w:tc></w:tr>"
    )
    kept = f"<w:tr><w:tc>{_HERE}</w:tc></w:tr>"
    source = _control(deleted + kept)

    data = filled.fill(source, {"name:a": "NEW"})

    assert built.starts(built.scan(source)) == {"name:a": "here"}
    assert _shown(data) == "goneNEW"


def test_row_settings_do_not_hide_a_start() -> None:
    """Checks the exception to a table's settings."""
    row = f"<w:tr><w:tblPrEx/><w:tc>{_HERE}</w:tc></w:tr>"

    assert built.starts(built.scan(_control(row))) == {"name:a": "here"}


def _run(mark: str, text: str) -> str:
    return f"<w:r><w:rPr><w:b/>{mark}</w:rPr><w:t>{text}</w:t></w:r>"


_HIDING = ("<w:vanish/>", "<w:webHidden/>", '<w:specVanish w:val="1"/>')


@pytest.mark.parametrize("mark", _HIDING)
@pytest.mark.parametrize("rest", ["", "<w:r><w:t>shown</w:t></w:r>"])
def test_an_answer_takes_over_no_hiding(mark: str, rest: str) -> None:
    """Checks hidden text that comes first, alone or before more."""
    source = _control(_run(mark, "old") + rest)

    data = filled.fill(source, {"name:a": "NEW"})

    root = filled.part(data)
    assert _shown(data) == "NEW"
    assert not filled.find(root, ".//w:vanish")
    assert not filled.find(root, ".//w:webHidden")
    assert not filled.find(root, ".//w:specVanish")
    assert len(filled.find(root, ".//w:r/w:rPr/w:b")) == 1


def test_a_hiding_that_is_switched_off_stays() -> None:
    """Checks a mark that shows text which its style hides."""
    source = _control(_run('<w:vanish w:val="0"/>', "old"))

    data = filled.fill(source, {"name:a": "NEW"})

    assert b"vanish" in etree.tostring(filled.part(data))
