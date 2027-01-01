"""Tests which places of an upload the gallery's copy shows as boxes."""

import documents
import filled
import gallery_copies
from lxml import etree
import pytest


def _box(name: str) -> str:
    return f"\u202f{name}\u202f"


def _run(text: str, look: str = "") -> str:
    return (
        f'<w:r><w:rPr>{look}</w:rPr><w:t xml:space="preserve">{text}</w:t>'
        "</w:r>"
    )


def _copy(body: str) -> etree._Element:
    """Returns the main part of the gallery's copy of a body."""
    copy, pictured = gallery_copies.make(
        documents.docx(body + gallery_copies.END)
    )
    assert pictured
    return filled.part(copy)


def _shown(body: str) -> list[str]:
    """Returns what each paragraph of the copy shows, but for the last."""
    return filled.paragraphs(_copy(body))[:-1]


def _looks(root: etree._Element) -> list[tuple[str, list[str]]]:
    """Returns the text and properties of each run of the first paragraph."""
    paragraph = filled.find(root, ".//w:p")[0]
    return [
        (
            "".join(node.text or "" for node in filled.find(run, "w:t")),
            [
                etree.QName(child).localname
                + "="
                + "".join(map(str, child.attrib.values()))
                for child in filled.find(run, "w:rPr/*")
            ],
        )
        for run in filled.find(paragraph, ".//w:r")
    ]


_BOX_LOOK = ["color=1B4470", "u=none", "shd=clearautoDCE9F8"]


@pytest.mark.parametrize(
    "body",
    [
        documents.paragraph("Dear {{ customer_name }},"),
        documents.paragraph("Dear {{", "customer_name", "}},"),
    ],
    ids=["one run", "three runs"],
)
def test_marker(body: str) -> None:
    """A name shows as typed, without braces or the spaces beside them."""
    assert _shown(body) == ["Dear " + _box("customer_name") + ","]


def test_look() -> None:
    """A box keeps the first character's font and size, in its own colors."""
    font = '<w:rFonts w:ascii="Arial"/><w:sz w:val="40"/>'
    other = (
        '<w:color w:val="FF0000"/><w:highlight w:val="black"/>'
        '<w:u w:val="single"/><w:shd w:val="clear" w:fill="000000"/>'
        "<w14:glow/>"
    )
    root = _copy(
        "<w:p>" + _run("A {{na", font + other) + _run("me}} b") + "</w:p>"
    )
    kept = ["rFonts=Arial", "sz=40"]
    original = [
        *kept,
        "color=FF0000",
        "highlight=black",
        "u=single",
        "shd=clear000000",
        "glow=",
    ]
    assert _looks(root) == [
        ("A ", original),
        (_box("name"), [*kept, *_BOX_LOOK]),
        (" b", []),
    ]


def test_beside_other_content() -> None:
    """Text, tabs, breaks and hyphens beside a name stay in order."""
    body = (
        "<w:p><w:r><w:t>{{a}} and {{b}}{{c}}</w:t><w:tab/>"
        "<w:t>{{e</w:t><w:noBreakHyphen/><w:t>f}}</w:t><w:br/>"
        "<w:t>end</w:t></w:r></w:p>"
    )
    first = _box("a") + " and " + _box("b") + _box("c")
    text = first + "\t" + _box("e-f") + "\nend"
    assert _shown(body) == [text]


def test_unseen_spaces() -> None:
    """Spaces that Word does not show stay unseen."""
    assert _shown(documents.paragraph("  {{a}} b  ")) == [_box("a") + " b"]


_BOXED_TEXT = documents.paragraph("{{boxed}}")
_TABLE = f"<w:tbl><w:tr><w:tc>{_BOXED_TEXT}</w:tc></w:tr></w:tbl>"
# Word saves a text box in two forms.
_TEXT_BOX = (
    '<w:p><w:r><mc:AlternateContent><mc:Choice Requires="w14">'
    f"<w:drawing><w:txbxContent>{_BOXED_TEXT}</w:txbxContent></w:drawing>"
    "</mc:Choice><mc:Fallback><w:pict><w:txbxContent>"
    f"{_BOXED_TEXT}</w:txbxContent></w:pict></mc:Fallback>"
    "</mc:AlternateContent></w:r></w:p>"
)
_LINK = f'<w:p><w:hyperlink w:anchor="a">{_run("{{a}}")}</w:hyperlink></w:p>'
_INSERTED = f'<w:p><w:ins w:id="1" w:author="a">{_run("{{a}}")}</w:ins></w:p>'


@pytest.mark.parametrize(
    "body",
    [_TABLE, _TEXT_BOX, _LINK, _INSERTED],
    ids=["table", "text box", "link", "tracked insertion"],
)
def test_places(body: str) -> None:
    """A name is a box wherever the form fills it."""
    root = _copy(body)
    text = "".join(filled.paragraphs(root)[:-1])
    assert "{{" not in text
    assert "\u202f" in text


def test_headers_and_footers() -> None:
    """Names outside the body are boxes too."""
    source = documents.docx(
        gallery_copies.END,
        parts={
            "word/header1.xml": documents.part(
                "hdr", documents.paragraph("{{head}}")
            ),
            "word/footer1.xml": documents.part(
                "ftr", documents.paragraph("{{foot}}")
            ),
        },
        links=(("header", "header1.xml"), ("footer", "footer1.xml")),
    )
    copy = gallery_copies.make(source)[0]
    for name, field in (("header1", "head"), ("footer1", "foot")):
        root = filled.part(copy, f"word/{name}.xml")
        assert filled.paragraphs(root) == [_box(field)]


_EQUATION = (
    '<w:p><m:oMath xmlns:m="http://schemas.openxmlformats.org/'
    'officeDocument/2006/math"><m:r><w:t>{{sum}}</w:t></m:r></m:oMath></w:p>'
)
_LOCKED = documents.control(
    "", documents.paragraph("{{locked}}"), lock="sdtContentLocked"
)


@pytest.mark.parametrize(
    "body",
    [documents.paragraph("An {{unclosed name"), _LOCKED, _EQUATION],
    ids=["unclosed", "locked", "equation"],
)
def test_not_filled(body: str) -> None:
    """Text that the form does not fill stays as typed."""
    uploaded = filled.part(documents.docx(body + gallery_copies.END))
    shown = _shown(body)
    assert shown == filled.paragraphs(uploaded)[:-1]
    assert "\u202f" not in "".join(shown)


def test_deleted_name() -> None:
    """A name that a tracked change deleted stays as typed."""
    body = (
        '<w:p><w:del w:id="1" w:author="a"><w:r><w:delText>{{old}}'
        "</w:delText></w:r></w:del></w:p>"
    )
    text = filled.find(_copy(body), ".//w:delText")
    assert [node.text for node in text] == ["{{old}}"]


def test_hidden_name() -> None:
    """A hidden name stays hidden."""
    root = _copy("<w:p>" + _run("{{a}}", "<w:vanish/>") + "</w:p>")
    assert _looks(root) == [(_box("a"), ["vanish=", *_BOX_LOOK])]


_PROMPT = "<w:showingPlcHdr/>"
_LIST = documents.choices("dropDownList", ("First", "a"))


def _inline(kind: str, content: str | None = None, **settings: str) -> str:
    held = documents.paragraph_run("Click here") if content is None else content
    return f"<w:p>{documents.control(kind, held, **settings)}</w:p>"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (_inline(_PROMPT + documents.TEXT, title="Client name"), "Client name"),
        (_inline(_PROMPT + documents.TEXT, tag="first_day"), "First day"),
        (_inline(_PROMPT + documents.TEXT), "Text 1"),
        (_inline(_PROMPT + documents.DATE), "Date 1"),
        (_inline(_PROMPT + _LIST), "Choice 1"),
        (_inline(documents.TEXT, documents.paragraph_run("  ")), "Text 1"),
        (_inline(documents.TEXT, ""), "Text 1"),
        (
            documents.control(documents.TEXT, documents.paragraph("")),
            "Text 1",
        ),
    ],
    ids=[
        "title",
        "tag",
        "no name",
        "date",
        "list",
        "spaces",
        "nothing",
        "around a paragraph",
    ],
)
def test_empty_control(body: str, expected: str) -> None:
    """An empty control shows the title or label that the form gives it."""
    assert _shown(body) == [_box(expected)]


def test_empty_control_look() -> None:
    """A box keeps the look of the prompt that it replaces."""
    prompt = _run("Click here", '<w:rStyle w:val="PlaceholderText"/>')
    root = _copy(_inline(_PROMPT + documents.TEXT, prompt))
    assert _looks(root) == [
        (_box("Text 1"), ["rStyle=PlaceholderText", *_BOX_LOOK])
    ]


def test_run_less_control_look() -> None:
    """A control that holds no text gives its box its own settings."""
    own = '<w:rPr><w:sz w:val="40"/></w:rPr>'
    root = _copy(_inline(own + documents.TEXT, ""))
    assert _looks(root) == [(_box("Text 1"), ["sz=40", *_BOX_LOOK])]


def test_hidden_control() -> None:
    """A hidden control stays hidden."""
    root = _copy(
        _inline(_PROMPT + documents.TEXT, _run("Click", "<w:vanish/>"))
    )
    assert _looks(root) == [(_box("Text 1"), ["vanish=", *_BOX_LOOK])]


@pytest.mark.parametrize(
    "body",
    [
        _inline(documents.TEXT, documents.paragraph_run("Ada")),
        _inline("<w14:checkbox/>", documents.paragraph_run("\u2610")),
        _inline(_PROMPT + documents.TEXT, lock="sdtContentLocked"),
        _inline(documents.DATE, documents.paragraph_run("April")),
    ],
    ids=["value", "tick box", "locked prompt", "value with a notice"],
)
def test_kept_control(body: str) -> None:
    """A saved value, a tick box and a locked prompt stay."""
    uploaded = filled.part(documents.docx(body + gallery_copies.END))
    assert _shown(body) == filled.paragraphs(uploaded)[:-1]


@pytest.mark.parametrize(
    ("names", "boxed"), [(5_000, True), (5_001, False)], ids=["most", "more"]
)
def test_most_boxes(names: int, boxed: bool) -> None:
    """With more than 5,000 empty places, every field shows as typed."""
    # The last paragraph holds one of them, and the control another.
    body = documents.paragraph("{{a}}" * (names - 2)) + _inline(
        _PROMPT + documents.TEXT
    )
    shown = "".join(_shown(body))
    assert ("{{" in shown) is not boxed
    assert shown.count("\u202f") == (2 * (names - 1) if boxed else 0)
    assert shown.endswith("Click here") is not boxed
