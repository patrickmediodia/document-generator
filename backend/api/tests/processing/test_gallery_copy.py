"""Tests what the gallery's copy of an upload shows of its content controls."""

import re

import documents
import filled
import gallery_copies
import pytest

_DATE = '<w:date w:fullDate="2034-04-02T00:00:00Z"/>'
_BOX = '<w14:checkbox><w14:checked w14:val="1"/></w14:checkbox>'
_LIST = (
    '<w:dropDownList w:lastValue="b"><w:listItem w:value="a" '
    'w:displayText="First"/><w:listItem w:value="b" w:displayText="Second"/>'
    "</w:dropDownList>"
)
_COMBO = '<w:comboBox><w:listItem w:value="c"/></w:comboBox>'
_BOUND = (
    '<w:text/><w:dataBinding w:xpath="/x" '
    'w:storeItemID="{00000000-0000-0000-0000-000000000000}"/>'
)


def _inline(kind: str, text: str, **settings: str) -> str:
    run = documents.paragraph_run(text)
    return f"<w:p>{documents.control(kind, run, **settings)}</w:p>"


def _text_box(content: str) -> str:
    return (
        '<w:p><w:r><mc:AlternateContent><mc:Choice Requires="w14">'
        f"<w:drawing><w:txbxContent>{content}</w:txbxContent></w:drawing>"
        '</mc:Choice><mc:Fallback><w:pict><v:textbox xmlns:v="urn:schemas-'
        f'microsoft-com:vml"><w:txbxContent>{content}</w:txbxContent>'
        "</v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>"
    )


_ROW = documents.paragraph("Row")
_CONTROLS = {
    "text": _inline(documents.TEXT, "Ada Lovelace", tag="name"),
    "date": _inline(_DATE, "2 April 2034", tag="day"),
    "list": _inline(_LIST, "Second", tag="pick"),
    "combo": _inline(_COMBO, "Typed by hand", tag="combo"),
    "checkbox": _inline(_BOX, "\u2612", tag="agree"),
    "marker": documents.paragraph("Dear {{name}},"),
    "data bound": _inline(_BOUND, "Text in the control"),
    "content locked": _inline(_LIST, "Second", lock="contentLocked"),
    "locked": _inline(_DATE, "April", lock="sdtContentLocked"),
    "nested": documents.control(
        "", _inline(documents.TEXT, "Inner", tag="inner"), tag="outer"
    ),
    "group": documents.control("<w:group/>", _inline(_DATE, "Grouped")),
    "Google Docs wrapper": documents.control(
        "", _inline(documents.TEXT, "Wrapped"), tag="goog_rdk_0"
    ),
    "table": "<w:tbl><w:tr><w:tc>"
    + _inline(_LIST, "In a cell")
    + "</w:tc></w:tr>"
    + documents.control("", f"<w:tr><w:tc>{_ROW}</w:tc></w:tr>")
    + "</w:tbl>",
    "text box": _text_box(_inline(_DATE, "Boxed")),
}


def _boxed(text: str) -> str:
    """Returns the text with each `{{name}}` as its box shows it."""
    return re.sub(r"\{\{(\w+)\}\}", "\u202f\\1\u202f\u2060", text)


def _assert_as_uploaded(source: bytes, *names: str) -> None:
    copy, pictured = gallery_copies.make(source)
    assert pictured
    for name in names:
        uploaded = filled.part(source, name)
        shown = filled.part(copy, name)
        assert not filled.find(shown, ".//w:sdt")
        expected = [_boxed(text) for text in filled.paragraphs(uploaded)]
        assert filled.paragraphs(shown) == expected
        assert "".join(filled.paragraphs(shown))


@pytest.mark.parametrize("body", _CONTROLS.values(), ids=_CONTROLS)
def test_shows_upload(body: str) -> None:
    """Both exports show what the control holds."""
    source = documents.docx(body + gallery_copies.END)
    _assert_as_uploaded(source, "word/document.xml")


def test_headers_and_footers() -> None:
    """Controls outside the body show what they hold too."""
    source = documents.docx(
        gallery_copies.END,
        parts={
            "word/header1.xml": documents.part(
                "hdr", _inline(_COMBO, "Head") + documents.paragraph("{{a}}")
            ),
            "word/footer1.xml": documents.part("ftr", _inline(_BOX, "\u2612")),
        },
        links=(("header", "header1.xml"), ("footer", "footer1.xml")),
    )
    _assert_as_uploaded(source, "word/header1.xml", "word/footer1.xml")


@pytest.mark.parametrize(
    "body",
    [
        _inline(documents.TEXT, "Kept").replace(
            "</w:sdt>", "<w:sdtContent/></w:sdt>"
        ),
        _inline(documents.TEXT, "Kept")
        + '<w:p><w:r><w:commentReference w:id="1"/></w:r></w:p>',
        documents.control(
            documents.TEXT,
            '<w:p><w:del w:id="1" w:author="a"><w:r><w:delText>x</w:delText>'
            "</w:r></w:del></w:p>",
        ),
    ],
    ids=["two content elements", "comment", "tracked deletion"],
)
def test_pictures_any_content(body: str) -> None:
    """Content that Writer draws its own way still gets a thumbnail."""
    source = documents.docx(body + gallery_copies.END)
    assert gallery_copies.make(source)[1]


def test_no_answers() -> None:
    """Filling the form puts no answer into the gallery's copy."""
    source = documents.docx(
        _CONTROLS["text"]
        + _CONTROLS["list"]
        + _CONTROLS["date"]
        + _CONTROLS["marker"]
        + gallery_copies.END
    )
    answers: dict[str, str | bool] = {
        "name:name": "Grace Hopper",
        "name:pick": "First",
        "name:day": "2051-07-13",
        "name:field": "Answered",
    }
    download = filled.fill(source, answers)
    for answer in ("Grace Hopper", "First", "2051-07-13", "Answered"):
        assert answer.encode() in filled.entries(download)["word/document.xml"]

    copy = gallery_copies.make(source)[0]

    for content in filled.entries(copy).values():
        for answer in ("Grace Hopper", "2051", "Answered"):
            assert answer.encode() not in content
