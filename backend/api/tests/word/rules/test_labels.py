"""Tests that each part of a document is used as what it is labelled."""

import documents
import pytest

from app import api_models
from app import errors
from app.word.package import packages
from app.word.package import xml_reading

Code = api_models.ErrorCode
_R = (
    "xmlns:r="
    '"http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
_STRICT = 'xmlns:s="http://purl.oclc.org/ooxml/wordprocessingml/main"'
_CHUNK = f'<w:altChunk {_R} r:id="r0"/>'
_A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
_V = 'xmlns:v="urn:schemas-microsoft-com:vml"'
_SETTINGS = "word/settings.xml"
_TEMPLATE = "file:///C:/Templates/a.dotx"
_MS = "http://schemas.microsoft.com/office/"
_CUSTOM = f"{_MS}2007/relationships/customData"
_THUMBNAIL = (
    "http://schemas.openxmlformats.org/package/2006/relationships/"
    "metadata/thumbnail"
)


def _refused(data: bytes) -> tuple[api_models.ErrorCode, str]:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    return caught.value.code, caught.value.message


def _refuses(data: bytes, named: str) -> None:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    assert caught.value.code == Code.UNSAFE_CONTENT
    assert named in caught.value.message


@pytest.mark.parametrize(
    "body",
    [
        _CHUNK,
        f"<w:tbl><w:tr><w:tc>{_CHUNK}<w:p/></w:tc></w:tr></w:tbl>",
        (
            f"<mc:AlternateContent><mc:Fallback>{_CHUNK}</mc:Fallback>"
            "</mc:AlternateContent>"
        ),
        f'<s:altChunk {_STRICT} {_R} r:id="r0"/>',
        f'<w:subDoc {_R} r:id="r0"/>',
        f'<w:r><w:object><w:control {_R} r:id="r0"/></w:object></w:r>',
        f'<s:control {_STRICT} {_R} r:id="r0"/>',
    ],
    ids=[
        "chunk",
        "in-a-cell",
        "in-a-fallback",
        "strict-chunk",
        "sub-document",
        "control",
        "strict-control",
    ],
)
def test_refuses_imported_files_and_controls(body: str) -> None:
    """Checks elements that bring in another file, however they are placed."""
    data = documents.docx(body, links=(("image", "a.html"),))

    _refuses(data, "imported file")


@pytest.mark.parametrize("kind", ["image", "customXml", "chart"])
def test_refuses_an_imported_file_under_any_label(kind: str) -> None:
    """Checks that the relationship's type does not decide."""
    data = documents.docx(_CHUNK, links=((kind, "a.html"),))

    _refuses(data, "imported file")


def _section(reference: str) -> str:
    return (
        f'<w:p><w:pPr><w:sectPr><w:{reference} {_R} w:type="default" '
        'r:id="r0"/></w:sectPr></w:pPr></w:p>'
    )


def _link(element: str) -> str:
    return f"<w:p><w:r><w:t>a</w:t></w:r>{element}</w:p>"


def _settings(kind: str) -> bytes:
    """Builds a document whose settings name an attached template.

    Returns:
        The package's bytes.
    """
    return documents.docx(
        parts={
            _SETTINGS: documents.part(
                "settings", f'<w:attachedTemplate {_R} r:id="r0"/>'
            ),
            "word/_rels/settings.xml.rels": documents.relationships(
                (kind, _TEMPLATE, "External")
            ),
        },
        links=(("settings", "settings.xml"),),
    )


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        (_section("headerReference"), "image"),
        (_section("headerReference"), "customXml"),
        (_section("headerReference"), "footer"),
        (_section("footerReference"), "header"),
        (_link(f'<w:hyperlink {_R} r:id="r0"/>'), "image"),
        (_link(f'<a:hlinkClick {_A} {_R} r:id="r0"/>'), "image"),
        (_link(f'<a:hlinkHover {_A} {_R} r:id="r0"/>'), "chart"),
        (_link(f'<a:hlinkMouseOver {_A} {_R} r:id="r0"/>'), "image"),
    ],
    ids=[
        "header-picture",
        "header-custom",
        "header-footer",
        "footer-header",
        "link",
        "drawing-click",
        "drawing-hover",
        "drawing-mouse-over",
    ],
)
def test_refuses_a_header_footer_or_link_with_another_label(
    body: str, kind: str
) -> None:
    """Checks the elements that need one type of relationship."""
    data = documents.docx(
        body, parts={"word/a.bin": "<a/>"}, links=((kind, "a.bin"),)
    )

    _refuses(data, "labelled")


@pytest.mark.parametrize(
    "body",
    [
        f'<a:blip {_A} {_R} r:embed="r0"/>',
        f'<a:blip {_A} {_R} r:link="r0"/>',
        f'<v:imagedata {_V} {_R} r:id="r0"/>',
        f'<v:imagedata {_V} o:relid="r0"/>',
        _section("headerReference"),
        (
            '<a:blip xmlns:s="http://purl.oclc.org/ooxml/officeDocument/'
            f'relationships" {_A} s:embed="r0"/>'
        ),
    ],
    ids=["embed", "linked", "vml", "vml-relid", "header", "strict"],
)
def test_refuses_a_link_label_on_anything_but_a_link(body: str) -> None:
    """Checks every way that an element names a relationship."""
    data = documents.docx(
        body, links=(("hyperlink", "https://example.invalid/a", "External"),)
    )

    _refuses(data, "labelled")


def test_refuses_the_template_label_on_a_picture() -> None:
    """Checks the other type that reaches outside the file."""
    data = documents.docx(
        f'<a:blip {_A} {_R} r:link="r0"/>',
        links=(("attachedTemplate", _TEMPLATE, "External"),),
    )

    _refuses(data, "labelled")


def test_judges_every_relationship_of_one_id() -> None:
    """Checks that a second relationship does not hide the first."""
    listed = documents.relationships(("header", "a.xml"), ("image", "a.xml"))
    data = documents.docx(
        _section("headerReference"),
        parts={
            "word/a.xml": documents.part("hdr", "<w:p/>"),
            "word/_rels/document.xml.rels": listed.replace('"r1"', '"r0"'),
        },
    )

    _refuses(data, "labelled")


@pytest.mark.parametrize(
    "entries",
    [
        (("image", "a.xml"), ("header", "b.xml")),
        (("header", "b.xml"), ("image", "a.xml")),
    ],
    ids=["picture-first", "header-first"],
)
def test_judges_a_repeated_id_whichever_type_comes_first(
    entries: tuple[tuple[str, str], tuple[str, str]],
) -> None:
    """Checks that neither entry of one ID stands for both."""
    listed = documents.relationships(*entries)
    data = documents.docx(
        _section("headerReference"),
        parts={
            "word/a.xml": documents.part("hdr", "<w:p/>"),
            "word/b.xml": documents.part("hdr", "<w:p/>"),
            "word/_rels/document.xml.rels": listed.replace('"r1"', '"r0"'),
        },
    )

    _refuses(data, "labelled")


def test_judges_the_uses_in_a_header() -> None:
    """Checks that each part is judged by its own relationships."""
    data = documents.docx(
        parts={
            "word/a.xml": documents.part(
                "hdr", _link(f'<w:hyperlink {_R} r:id="r0"/>')
            ),
            "word/_rels/a.xml.rels": documents.relationships(("image", "b")),
        },
        links=(("header", "a.xml"),),
    )

    _refuses(data, "labelled")


def test_refuses_an_imported_file_under_a_link_label() -> None:
    """Checks the type that the rule about links sees first."""
    data = documents.docx(_CHUNK, links=(("hyperlink", "#a.html"),))

    _refuses(data, "imported file")


def test_accepts_each_element_with_its_own_label() -> None:
    """Checks headers, footers, links and the attached template."""
    body = (
        _link(f'<w:hyperlink {_R} r:id="r2"/>')
        + f'<w:sectPr {_R}><w:headerReference w:type="default" r:id="r0"/>'
        '<w:footerReference w:type="default" r:id="r1"/></w:sectPr>'
    )
    data = documents.docx(
        body,
        parts={
            "word/h.xml": documents.part("hdr", "<w:p/>"),
            "word/f.xml": documents.part("ftr", "<w:p/>"),
        },
        links=(
            ("header", "h.xml"),
            ("footer", "f.xml"),
            ("hyperlink", "https://example.invalid/a", "External"),
        ),
    )

    assert packages.open_package(data)
    assert packages.open_package(_settings("attachedTemplate"))


def test_is_not_misled_by_relationships_that_no_part_has() -> None:
    """Checks a list outside a _rels folder, which is nobody's."""
    data = documents.docx(
        _section("headerReference"),
        parts={
            "word/a.bin": "<a/>",
            "word/b/document.xml.rels": documents.relationships(
                ("header", "a.bin")
            ),
        },
        links=(("image", "a.bin"),),
    )

    _refuses(data, "labelled")


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        ("header", "a.rels"),
        ("comments", "a.rels"),
        ("image", "a.rels"),
        ("image", "b.rels"),
    ],
)
def test_checks_a_relationships_part_as_content_too(
    kind: str, target: str
) -> None:
    """Checks a part that could be read both ways, linked or not."""
    data = documents.docx(
        parts={"word/a.rels": documents.part("hdr", _CHUNK)},
        links=((kind, target),),
    )

    # As a picture, it is XML that is not a drawing.
    pictured = (kind, target) == ("image", "a.rels")
    _refuses(data, "picture" if pictured else "imported file")


def test_refuses_a_target_that_names_its_own_folder() -> None:
    """Checks a layout that would put a relationships part among fields."""
    data = documents.archive(
        {
            "[Content_Types].xml": documents.content_types(
                {"a.rels/b.xml": documents.MAIN}
            ),
            "_rels/.rels": documents.relationships(
                ("officeDocument", "a.rels/b.xml")
            ),
            "a.rels/b.xml": documents.part("document", "<w:body/>"),
            "a.rels/_rels/b.xml.rels": documents.relationships(("header", ".")),
            "a.rels": documents.relationships(),
        }
    )

    _refuses(data, "labelled")


_UNNAMED = "word/a.bin"


@pytest.mark.parametrize(
    ("kind", "root", "content", "named"),
    [
        (
            "numbering",
            "numbering",
            '<o:OLEObject Type="Embed"/>',
            "imported file",
        ),
        ("comments", "comments", _CHUNK, "imported file"),
        (
            "settings",
            "settings",
            '<w:mailMerge><w:query w:val="x"/></w:mailMerge>',
            "mail merge",
        ),
        ("header", "hdr", _CHUNK, "imported file"),
    ],
)
def test_checks_a_part_that_its_label_says_is_xml(
    kind: str, root: str, content: str, named: str
) -> None:
    """Checks a part whose name and content type do not say XML."""
    data = documents.docx(
        parts={_UNNAMED: documents.part(root, content)},
        links=((kind, "a.bin"),),
        types={_UNNAMED: "application/octet-stream"},
    )

    _refuses(data, named)


def test_checks_such_a_part_that_another_part_links_to() -> None:
    """Checks the relationships of every part, not only the main one."""
    data = documents.docx(
        parts={
            "word/b.xml": "<b/>",
            "word/_rels/b.xml.rels": documents.relationships(
                ("comments", "a.bin")
            ),
            _UNNAMED: documents.part("comments", _CHUNK),
        },
        types={_UNNAMED: "application/octet-stream"},
    )

    _refuses(data, "imported file")


@pytest.mark.parametrize(
    "kind",
    [
        "image",
        "font",
        "printerSettings",
        "http://schemas.microsoft.com/office/2007/relationships/hdphoto",
        "http://schemas.microsoft.com/office/2007/relationships/customData",
        (
            "http://schemas.openxmlformats.org/package/2006/relationships/"
            "metadata/thumbnail"
        ),
    ],
)
def test_leaves_a_part_that_its_label_says_is_binary(kind: str) -> None:
    """Checks the types whose parts are not XML."""
    # A picture must also start as one.
    pictures = ("image", "/hdphoto")
    content = b"\x89PNG\r\n\x1a\n" if kind.endswith(pictures) else b"\0\1"
    data = documents.docx(
        parts={_UNNAMED: content},
        links=((kind, "a.bin"),),
        types={_UNNAMED: "application/octet-stream"},
    )

    assert packages.open_package(data)


def test_counts_such_a_part_toward_the_xml_limit() -> None:
    """Checks the size of a part that only its label marks as XML."""
    # Short texts and few elements, so that only the limit on size refuses it.
    pieces = xml_reading.MAX_XML_BYTES // 1_000_000 + 1
    data = documents.docx(
        parts={
            _UNNAMED: b"<a>" + (b" " * 1_000_000 + b"<b/>") * pieces + b"</a>"
        },
        links=(("numbering", "a.bin"),),
        types={_UNNAMED: "application/octet-stream"},
    )

    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    assert caught.value.code == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize(
    "target", ["a.docx", "../../a", "/word/a.xml", "%23top", "\\a"]
)
def test_refuses_a_link_that_is_not_a_place_in_the_document(
    target: str,
) -> None:
    """Checks links marked as inside the file."""
    data = documents.docx(links=(("hyperlink", target),))

    _refuses(data, "place in the document")


@pytest.mark.parametrize("namespace", ["urn:x", ""], ids=["other", "none"])
@pytest.mark.parametrize(
    ("entry", "body", "named"),
    [
        (("hyperlink", "file:///a", "External"), "<w:p/>", "link"),
        (("image", "a.xml"), _section("headerReference"), "labelled"),
    ],
    ids=["outside-link", "header-picture"],
)
def test_judges_a_relationship_in_any_namespace(
    namespace: str,
    entry: tuple[str, str] | tuple[str, str, str],
    body: str,
    named: str,
) -> None:
    """Checks entries that LibreOffice reads whatever their namespace."""
    listed = documents.relationships(entry)
    data = documents.docx(
        body,
        parts={
            "word/a.xml": "<a/>",
            "word/_rels/document.xml.rels": listed.replace(
                "<Relationship Id", f'<Relationship xmlns="{namespace}" Id'
            ),
        },
    )

    _refuses(data, named)


@pytest.mark.parametrize(
    "target", ["", "\u3000#x", "\u00a0#x", "\u2003", "a#x"]
)
def test_refuses_a_link_inside_the_file_without_a_place(target: str) -> None:
    """Checks that only XML white space is dropped from such a link."""
    data = documents.docx(links=(("hyperlink", target),))

    _refuses(data, "place in the document")


@pytest.mark.parametrize("target", ["#top", " &#9;&#10;&#13;#_Toc1 "])
def test_accepts_a_place_with_xml_white_space_around_it(target: str) -> None:
    """Checks the four characters that XML takes for white space."""
    assert packages.open_package(documents.docx(links=(("hyperlink", target),)))


def _online_picture(entry: tuple[str, str] | tuple[str, str, str]) -> bytes:
    """Builds a picture with a note of where it came from, as Word does.

    Args:
        entry: The relationship that the note names.

    Returns:
        The package's bytes.
    """
    body = (
        f'<a:blip {_A} {_R} r:embed="r0"><a:extLst><a:ext uri="x">'
        "<a1611:picAttrSrcUrl "
        'xmlns:a1611="http://schemas.microsoft.com/office/drawing/2016/11/main"'
        ' r:id="r1"/></a:ext></a:extLst></a:blip>'
    )
    return documents.docx(body, links=(("image", "NULL"), entry))


def test_accepts_the_source_address_of_an_online_picture() -> None:
    """Checks a picture that Word took from the web."""
    address = ("hyperlink", "https://example.invalid/a.png", "External")

    assert packages.open_package(_online_picture(address))


@pytest.mark.parametrize(
    ("entry", "named"),
    [
        (("hyperlink", "javascript:alert(1)", "External"), "a link that"),
        (("hyperlink", "file:///C:/a.png", "External"), "a link that"),
        (("image", "a.png"), "labelled"),
    ],
    ids=["script-address", "file-address", "picture-label"],
)
def test_judges_the_source_address_as_a_link(
    entry: tuple[str, str] | tuple[str, str, str], named: str
) -> None:
    """Checks what the note of a picture's source cannot name."""
    _refuses(_online_picture(entry), named)


def test_refuses_the_source_address_as_the_picture_itself() -> None:
    """Checks a picture that uses the link of its source as its own."""
    data = documents.docx(
        f'<a:blip {_A} {_R} r:embed="r0"/>',
        links=(("hyperlink", "https://example.invalid/a.png", "External"),),
    )

    _refuses(data, "labelled")


_EMBEDDERS = ["embedRegular", "embedBold", "embedItalic", "embedBoldItalic"]
_OWN = [
    *(("font", element) for element in _EMBEDDERS),
    ("printerSettings", "printerSettings"),
]
# A workbook outside a chart is refused before this, so it has its own test.
_UNREAD = ["font", "printerSettings", _CUSTOM, _THUMBNAIL] + [
    "http://schemas.openxmlformats.org/package/2006/relationships/"
    f"digital-signature/{name}"
    for name in ("origin", "certificate")
]
_DRAWN = {
    "chart": (
        '<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/'
        f'chart" {_R} r:id="r0"/>'
    ),
    **{
        f"diagram-{name}": (
            '<dgm:relIds xmlns:dgm="http://schemas.openxmlformats.org/'
            f'drawingml/2006/diagram" {_R} r:{name}="r0"/>'
        )
        for name in ("dm", "lo", "qs", "cs")
    },
    "picture": f'<v:imagedata {_V} {_R} r:id="r0"/>',
    "movie": (
        '<a:videoFile xmlns:a="http://schemas.openxmlformats.org/drawingml/'
        f'2006/main" {_R} r:link="r0"/>'
    ),
}


def _used(body: str, kind: str) -> bytes:
    return documents.docx(
        body,
        parts={"word/a.bin": b"<a/>"},
        links=((kind, "a.bin"),),
        types={"word/a.bin": "application/octet-stream"},
    )


@pytest.mark.parametrize("body", _DRAWN.values(), ids=_DRAWN.keys())
@pytest.mark.parametrize(
    "kind", _UNREAD, ids=[kind.rpartition("/")[2] for kind in _UNREAD]
)
def test_refuses_a_part_that_no_rule_reads_in_a_drawing(
    kind: str, body: str
) -> None:
    """Checks charts, diagrams and pictures under each unread label."""
    code, message = _refused(_used(body, kind))

    assert code == Code.UNSAFE_CONTENT
    assert "labelled" in message


def _chart(body: str) -> bytes:
    """Builds a chart with a workbook that something in it names.

    Returns:
        The package's bytes.
    """
    chart = (
        '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/'
        f'2006/chart" {_R}>{body}</c:chartSpace>'
    )
    kind = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
    return documents.docx(
        parts={
            "word/charts/c.xml": chart,
            "word/charts/_rels/c.xml.rels": documents.relationships(
                ("package", "a.xlsx")
            ),
            "word/charts/a.xlsx": documents.archive(
                {"xl/workbook.xml": "<workbook/>"}
            ),
        },
        links=(("chart", "charts/c.xml"),),
        types={"word/charts/c.xml": kind},
    )


@pytest.mark.parametrize("body", _DRAWN.values(), ids=_DRAWN.keys())
def test_refuses_a_workbook_in_a_drawing(body: str) -> None:
    """Checks the one place that can hold a workbook."""
    code, message = _refused(_chart(body))

    assert code == Code.UNSAFE_CONTENT
    assert "labelled" in message


def test_accepts_a_workbook_as_the_data_of_a_chart() -> None:
    """Checks the element made for it."""
    body = f'<c:externalData {_R} r:id="r0"/>'

    assert packages.open_package(_chart(body))


@pytest.mark.parametrize(("kind", "element"), _OWN)
def test_accepts_such_a_part_with_the_element_made_for_it(
    kind: str, element: str
) -> None:
    """Checks fonts and printer settings."""
    data = documents.docx(
        f'<w:{element} {_R} r:id="r0"/>',
        parts={"word/a.bin": b"\0\1"},
        links=((kind, "a.bin"),),
    )

    assert packages.open_package(data)


def _diagram(kind: str, *, pictured: bool = False) -> bytes:
    """Builds a diagram whose data names its drawing in the document's list.

    Args:
        kind: The label of the drawing.
        pictured: Whether the data part has a picture and a link of its own,
            the link with the same ID as the drawing.

    Returns:
        The package's bytes.
    """
    data = (
        '<dgm:dataModel xmlns:dgm="http://schemas.openxmlformats.org/'
        'drawingml/2006/diagram"><dsp:dataModelExt xmlns:dsp="http://schemas.'
        'microsoft.com/office/drawing/2008/diagram" relId="r1"/>'
        "</dgm:dataModel>"
    )
    parts: dict[str, str | bytes] = {
        "word/diagrams/data.xml": data,
        "word/drawing.bin": b"<a/>",
    }
    if pictured:
        parts["word/diagrams/_rels/data.xml.rels"] = documents.relationships(
            ("image", "picture.png"), ("hyperlink", "#a")
        )
    return documents.docx(
        _DRAWN["diagram-dm"],
        parts=parts,
        links=(
            ("diagramData", "diagrams/data.xml"),
            (kind, "drawing.bin"),
        ),
        types={"word/drawing.bin": "application/octet-stream"},
    )


@pytest.mark.parametrize(
    "kind", _UNREAD, ids=[kind.rpartition("/")[2] for kind in _UNREAD]
)
def test_refuses_a_diagram_drawing_under_an_unread_label(kind: str) -> None:
    """Checks the one name that a diagram's data gives in the document."""
    code, message = _refused(_diagram(kind))

    assert code == Code.UNSAFE_CONTENT
    assert "labelled" in message


@pytest.mark.parametrize("pictured", [False, True], ids=["alone", "pictured"])
def test_accepts_a_diagram_with_its_drawing(*, pictured: bool) -> None:
    """Checks that the data's own relationships do not stand for its drawing."""
    kind = f"{_MS}2007/relationships/diagramDrawing"

    assert packages.open_package(_diagram(kind, pictured=pictured))
