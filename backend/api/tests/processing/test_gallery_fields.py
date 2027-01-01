"""Tests what the gallery's copy of an upload shows of its Word fields."""

import documents
import filled
import gallery_copies
from lxml import etree
import pytest

_BEGIN = '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
_SEPARATE = '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
_END = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'


def _code(text: str) -> str:
    """Returns an instruction split over two runs."""
    middle = len(text) // 2
    return "".join(
        f'<w:r><w:instrText xml:space="preserve">{part}</w:instrText></w:r>'
        for part in (text[:middle], text[middle:])
    )


def _complex(code: str, saved: str | None) -> str:
    result = "" if saved is None else _SEPARATE + documents.paragraph_run(saved)
    return f"<w:p>{_BEGIN}{_code(code)}{result}{_END}</w:p>"


def _simple(code: str, saved: str | None) -> str:
    held = "" if saved is None else documents.paragraph_run(saved)
    instruction = code.replace('"', "&quot;")
    field = f'<w:fldSimple w:instr="{instruction}">{held}</w:fldSimple>'
    return f"<w:p>{field}</w:p>"


# Each code, its saved result, and whether Writer is left to draw it.
_FIELDS = (
    ("PAGE", "7", True),
    ("NUMPAGES", "9", True),
    ("PAGE", None, True),
    ('HYPERLINK "https://example.com"', "Example", True),
    ("FORMCHECKBOX", "", True),
    ("FORMDROPDOWN", "", True),
    ("SET kept 1", None, True),
    ('ASK name "Who?"', None, True),
    ('MACROBUTTON none "Click"', None, True),
    ("REF lost", None, True),
    ("DATE", "1 May 2001", False),
    ("DATE", None, False),
    ("TIME", "09:15", False),
    ("TIME", None, False),
    ("CREATEDATE", "2 May 2001", False),
    ("SAVEDATE", "3 May 2001", False),
    ("PRINTDATE", "4 May 2001", False),
    ("TITLE", "Offer", False),
    ("REF gone", "Clause 4", False),
    ("PAGEREF gone", "12", False),
    ('STYLEREF "Heading 1"', "Terms", False),
    ("TOC \\o", "Contents", False),
    ("FILENAME", "offer.docx", False),
    ('IF 1 = 1 "yes" "no"', "no", False),
    ("= 1 + 1", "3", False),
    ("= 1 + 2", "", False),
    ("SECTION", "2", False),
    ("SEQ Figure", "5", False),
    ("AUTHOR", "Ada", False),
    ("MERGEFIELD city", "London", False),
    ("CITATION doe", "(Doe)", False),
    ("FORMTEXT", "Typed", False),
)


def _codes(paragraph: etree._Element) -> str:
    """Returns the instructions that a paragraph still holds."""
    simple = [
        node.get(filled.qualified("w:instr"), "")
        for node in filled.find(paragraph, ".//w:fldSimple")
    ]
    run = [node.text or "" for node in filled.find(paragraph, ".//w:instrText")]
    return "".join(simple + run)


def _shows(copy: bytes, name: str) -> list[tuple[str, str]]:
    """Returns the code and the text of each paragraph with either."""
    return [
        (_codes(node), filled.shown(node))
        for node in filled.find(filled.part(copy, name), ".//w:p")
        if _codes(node) or filled.shown(node)
    ]


def _placed(place: str, paragraphs: str) -> tuple[bytes, str]:
    if place == "body":
        return documents.docx(paragraphs + gallery_copies.END), (
            "word/document.xml"
        )
    if place == "control":
        body = documents.control("", paragraphs) + gallery_copies.END
        return documents.docx(body), "word/document.xml"
    root = "hdr" if place == "header" else "ftr"
    name = f"{place}1.xml"
    source = documents.docx(
        gallery_copies.END,
        parts={f"word/{name}": documents.part(root, paragraphs)},
        links=((place, name),),
    )
    return source, f"word/{name}"


@pytest.mark.parametrize("place", ["body", "header", "footer", "control"])
@pytest.mark.parametrize("form", [_complex, _simple])
def test_fields(place: str, form: object) -> None:
    """Fields give way to their saved results, unless Writer draws them."""
    build = _complex if form is _complex else _simple
    paragraphs = "".join(
        build(code.lower(), saved) for code, saved, _ in _FIELDS
    )
    source, name = _placed(place, paragraphs)

    copy, pictured = gallery_copies.make(source)

    assert pictured
    expected = [
        (code.lower() if live else "", saved or "")
        for code, saved, live in _FIELDS
        if live or saved
    ]
    shown = _shows(copy, name)
    if name == "word/document.xml":
        shown = shown[:-1]
    assert shown == expected


def _wrapped(code: str, inner: str, saved: str | None) -> str:
    """Returns a field whose code holds another field."""
    result = "" if saved is None else _SEPARATE + documents.paragraph_run(saved)
    return f"<w:p>{_BEGIN}{_code(code)}{inner}{result}{_END}</w:p>"


_INNER = (
    _BEGIN + _code("DATE") + _SEPARATE + documents.paragraph_run("d") + _END
)


_SIMPLE_INNER = (
    '<w:fldSimple w:instr="DATE"><w:r><w:t>d</w:t></w:r></w:fldSimple>'
)


@pytest.mark.parametrize(
    "inner",
    [_INNER, _SIMPLE_INNER],
    ids=["complex", "simple"],
)
def test_field_in_a_code(inner: str) -> None:
    """A field in another field's code goes with it."""
    source = documents.docx(
        _wrapped("IF ", inner, "shown") + gallery_copies.END
    )

    copy, pictured = gallery_copies.make(source)

    assert pictured
    assert _shows(copy, "word/document.xml")[:-1] == [("", "shown")]
    assert not filled.find(filled.part(copy), ".//w:fldChar")


def test_link_with_a_field_in_its_code() -> None:
    """A link with a saved result stays, whatever its code holds."""
    body = _wrapped('HYPERLINK "https://example.com/', _INNER, "Example")
    assert gallery_copies.make(documents.docx(body + gallery_copies.END))[1]


def test_field_in_a_result() -> None:
    """Fields in the saved result of another are settled on their own."""
    entries = (
        "<w:p>"
        + _BEGIN
        + _code("TOC")
        + _SEPARATE
        + "</w:p>"
        + _complex("PAGEREF a", "3")
        + _complex('HYPERLINK "#a"', "Terms")
        + f"<w:p>{_END}</w:p>"
    )
    source = documents.docx(entries + gallery_copies.END)

    copy, pictured = gallery_copies.make(source)

    assert pictured
    assert _shows(copy, "word/document.xml")[:-1] == [
        ("", "3"),
        ('HYPERLINK "#a"', "Terms"),
    ]
    assert len(filled.find(filled.part(copy), ".//w:fldChar")) == 3


_DATE = _complex("DATE", "1 May 2001")


def _in_branches(code: str, saved: str | None) -> str:
    """Returns a field whose code each branch of alternate content writes."""
    result = "" if saved is None else _SEPARATE + documents.paragraph_run(saved)
    written = f"<w:r><w:instrText>{code}</w:instrText></w:r>"
    branches = (
        f'<mc:AlternateContent><mc:Choice Requires="w14">{written}</mc:Choice>'
        f"<mc:Fallback>{written}</mc:Fallback></mc:AlternateContent>"
    )
    return f"<w:p>{_BEGIN}{branches}{result}{_END}</w:p>"


@pytest.mark.parametrize(
    "body",
    [
        _DATE
        + '<w:p><w:del w:id="1" w:author="a"><w:r><w:delText>x</w:delText>'
        "</w:r></w:del></w:p>",
        _DATE + '<w:p><w:moveFrom w:id="1" w:author="a"><w:r><w:t>x</w:t></w:r>'
        "</w:moveFrom></w:p>",
        _wrapped("MACROBUTTON a ", _INNER, None),
        "<w:p>" + _BEGIN + _code("DATE") + _SEPARATE * 2 + _END + "</w:p>",
        _in_branches("DATE", None),
        _in_branches("PAGE", "7"),
    ],
    ids=[
        "deletion",
        "move",
        "nested without result",
        "two separators",
        "date code in branches",
        "page code in branches",
    ],
)
def test_unsettled_fields(body: str) -> None:
    """Fields that the copy cannot settle stay, and keep the icon."""
    source = documents.docx(body + gallery_copies.END)

    copy, pictured = gallery_copies.make(source)

    assert not pictured
    before = filled.find(filled.part(source), ".//w:instrText")
    after = filled.find(filled.part(copy), ".//w:instrText")
    assert [node.text for node in after] == [node.text for node in before]
