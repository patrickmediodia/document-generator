"""Tests which places of an upload the gallery's copy shows as boxes."""

from unittest import mock

import documents
import filled
import gallery_copies
from lxml import etree
import pytest

from app.word.filling import boxes
from app.word.places import markers

_LINK_LOOK_MARK = "\u200e"


def _box(name: str) -> str:
    return f"\u202f{name}\u202f{_LINK_LOOK_MARK}"


def _boxed(name: str, look: list[str]) -> list[tuple[str, list[str]]]:
    """Returns the runs of one box over text with some properties."""
    return [
        (f"\u202f{name}\u202f", [*look, *_BOX_LOOK]),
        (_LINK_LOOK_MARK, look),
    ]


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


_BOX_LOOK = [
    "color=1B4470",
    "u=none",
    "shd=clearautoDCE9F8",
    "outline=0",
    "shadow=0",
    "emboss=0",
    "imprint=0",
]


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
        "<w:outline/><w:shadow/><w:emboss/><w:imprint/><w14:glow/>"
        '<w:rPrChange w:id="1" w:author="a"><w:rPr/></w:rPrChange>'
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
        "outline=",
        "shadow=",
        "emboss=",
        "imprint=",
        "glow=",
        "rPrChange=1a",
    ]
    box, mark = _boxed("name", kept)
    assert _looks(root) == [
        ("A ", original),
        box,
        (mark[0], original),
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


def test_references_beside_a_name() -> None:
    """A note or comment reference in the run of a name stays."""
    root = _copy(
        '<w:p><w:r><w:footnoteReference w:id="1"/><w:t>{{a}}</w:t>'
        '<w:commentReference w:id="2"/></w:r></w:p>'
    )
    kept = filled.find(root, ".//w:footnoteReference")
    kept += filled.find(root, ".//w:commentReference")
    assert len(kept) == 2


def test_unseen_spaces() -> None:
    """Spaces that Word does not show stay unseen."""
    assert _shown(documents.paragraph("  {{a}} b  ")) == [_box("a") + " b"]


_BOXED_TEXT = documents.paragraph("{{boxed}}")
_TABLE = f"<w:tbl><w:tr><w:tc>{_BOXED_TEXT}</w:tc></w:tr></w:tbl>"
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
    assert _looks(root) == _boxed("a", ["vanish="])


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
    assert _looks(root) == _boxed("Text 1", ["rStyle=PlaceholderText"])


def test_run_less_control_look() -> None:
    """A control that holds no text gives its box its own settings."""
    own = '<w:rPr><w:sz w:val="40"/></w:rPr>'
    root = _copy(_inline(own + documents.TEXT, ""))
    assert _looks(root) == _boxed("Text 1", ["sz=40"])


def test_hidden_control() -> None:
    """A hidden control stays hidden."""
    root = _copy(
        _inline(_PROMPT + documents.TEXT, _run("Click", "<w:vanish/>"))
    )
    assert _looks(root) == _boxed("Text 1", ["vanish="])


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
    in_control_and_last_paragraph = 2
    typed = "{{a}}" * (names - in_control_and_last_paragraph)
    body = documents.paragraph(typed) + _inline(_PROMPT + documents.TEXT)
    shown = "".join(_shown(body))
    assert ("{{" in shown) is not boxed
    assert shown.count("\u202f") == (2 * (names - 1) if boxed else 0)
    assert shown.endswith("Click here") is not boxed


def _tagged(title: str = "") -> str:
    prompt = _PROMPT + documents.TEXT
    return _inline(prompt, tag="client_name", title=title)


@pytest.mark.parametrize(
    ("titles", "labels"),
    [
        (("Client", ""), ("Client", "Client")),
        (("A", "B", ""), ("A", "B", "A / B")),
    ],
    ids=["one title", "two titles"],
)
def test_label_of_field(
    titles: tuple[str, ...], labels: tuple[str, ...]
) -> None:
    """An untitled control shows what the form calls its field."""
    body = "".join(map(_tagged, titles))
    assert _shown(body) == [_box(label) for label in labels]


def test_label_in_a_second_form_only() -> None:
    """A control that only the second form has shows its own label."""
    body = (
        '<w:p><w:r><mc:AlternateContent><mc:Choice Requires="w14">'
        "<w:drawing><w:txbxContent/></w:drawing></mc:Choice><mc:Fallback>"
        f"<w:pict><w:txbxContent>{_tagged()}</w:txbxContent></w:pict>"
        "</mc:Fallback></mc:AlternateContent></w:r></w:p>"
        f"{_inline(_PROMPT + documents.TEXT)}"
    )
    assert _box("Client name") in "".join(filled.paragraphs(_copy(body)))


_SMALL = '<w:sz w:val="40"/>'


@pytest.mark.parametrize(
    "link",
    [
        '<w:hyperlink w:anchor="a">{}</w:hyperlink>',
        '<w:fldSimple w:instr="HYPERLINK &quot;#a&quot;">{}</w:fldSimple>',
    ],
    ids=["link", "field"],
)
@pytest.mark.parametrize(
    "held",
    [
        _run("{{a}}", _SMALL),
        documents.control(_PROMPT + documents.TEXT, _run("?", _SMALL), tag="a"),
    ],
    ids=["name", "control"],
)
def test_box_that_ends_a_link(link: str, held: str) -> None:
    """The text before it keeps its look, as the last run is not the box."""
    body = "<w:p>" + link.format(_run("to ") + held) + "</w:p>"
    assert _looks(_copy(body))[-1] == (_LINK_LOOK_MARK, ["sz=40"])


_BRACE = _run("{{")
_CLOSE = _run("}}")
_BULK = "a" * 20_000
_HIDDEN = "<w:vanish/>"
_HIDDEN_NAME = _run("a", _HIDDEN)
_DELETION = (
    '<w:del w:id="1" w:author="a"><w:r><w:delText>x</w:delText></w:r></w:del>'
)


@pytest.mark.parametrize(
    "body",
    [
        "<w:p><w:r><w:t>{{a}}<!--c-->tail</w:t></w:r></w:p>",
        f"<w:p>{_BRACE}{_HIDDEN_NAME}{_CLOSE}</w:p>",
        "<w:p>"
        + _run("{{", _HIDDEN)
        + _run("a")
        + _run("}}", _HIDDEN)
        + "</w:p>",
        _inline(_PROMPT + documents.TEXT, _run("?") + _DELETION),
        _inline(documents.TEXT, _run(" ") + _DELETION),
        "<w:p>" + _run("{{a}}", f'<w:rFonts w:ascii="{_BULK}"/>') + "</w:p>",
        "<w:p>" + _run("{{a}}", f"<!--{_BULK}-->") + "</w:p>",
        "<w:p>" + _run("{{a}}", f"<w:b>{_BULK}</w:b>") + "</w:p>",
    ],
    ids=[
        "comment after a name",
        "hidden name",
        "hidden braces",
        "prompt beside a deletion",
        "spaces beside a deletion",
        "huge properties",
        "huge comment in properties",
        "huge text in properties",
    ],
)
def test_left_as_typed(body: str) -> None:
    """A place that a box could lose or show text of stays as it is."""
    uploaded = filled.part(documents.docx(body + gallery_copies.END))
    root = _copy(body)
    expected = filled.find(uploaded, ".//w:p")[0]
    shown = filled.find(root, ".//w:p")[0]
    assert "\u202f" not in "".join(filled.paragraphs(shown))
    texts = (".//w:t", ".//w:delText")
    for path in texts:
        assert [
            node.xpath("string()") for node in filled.find(shown, path)
        ] == [node.xpath("string()") for node in filled.find(expected, path)]


@pytest.mark.parametrize(
    "held",
    [
        _run("{{client_name}}"),
        _run("{{client_")
        + '<w:proofErr w:type="spellStart"/>'
        + _run("name}} "),
        "<w:r><w:lastRenderedPageBreak/><w:t>{{client_name}}</w:t></w:r>",
    ],
    ids=["one run", "split", "at the top of a page"],
)
def test_control_that_holds_only_a_name(held: str) -> None:
    """It is an empty field in the form, so it is a box."""
    body = _inline(documents.TEXT, held, title="Client")
    assert _shown(body) == [_box("Client")]


@pytest.mark.parametrize(
    "held",
    [
        _run("Dear {{a}}"),
        "<w:r><w:t>{{a}}</w:t><w:tab/></w:r>",
        _run("{{a}}{{b}}"),
        _run("{{a}}")
        + '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/'
        '2006/math"><m:r><m:t>x</m:t></m:r></m:oMath>',
    ],
    ids=["words", "tab", "two names", "equation"],
)
def test_control_that_holds_more_than_a_name(held: str) -> None:
    """It keeps what it holds."""
    assert "\u202f" not in _shown(_inline(documents.TEXT, held))[0]


def test_reads_each_text_once() -> None:
    """Names in one long text take no longer than the text is."""
    body = documents.paragraph("{{a}} {{b}} {{c}}")
    root = etree.fromstring(documents.part("document", body))
    with mock.patch.object(markers, "text_of", wraps=markers.text_of) as read:
        boxes.draw({"word/document.xml": root}, None)
    to_find_and_to_read = 2
    assert read.call_count == to_find_and_to_read


def test_long_properties_are_not_copied() -> None:
    """Their length is checked before anything copies them."""
    body = "<w:p>" + _run("{{a}}", f"<w:b>{_BULK}</w:b>") + "</w:p>"
    root = etree.fromstring(documents.part("document", body))
    with mock.patch("app.word.filling.content.reveal") as reveal:
        boxes.draw({"word/document.xml": root}, None)
    reveal.assert_not_called()
