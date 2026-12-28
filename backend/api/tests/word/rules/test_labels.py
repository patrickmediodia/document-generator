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


@pytest.mark.parametrize("kind", ["image", "customXml", "hyperlink", "chart"])
def test_refuses_an_imported_file_under_any_label(kind: str) -> None:
    """Checks that the relationship's type does not decide."""
    # A place, so that the rule about links does not refuse it first.
    data = documents.docx(_CHUNK, links=((kind, "#a.html"),))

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
        ("comments", "a.rels#x"),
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

    _refuses(data, "imported file")


def test_opens_a_part_that_is_also_the_folder_of_the_main_part() -> None:
    """Checks a layout that puts a relationships part among the field parts."""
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

    assert len(packages.open_package(data)) == 2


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
    data = documents.docx(
        parts={_UNNAMED: b"\0\1"},
        links=((kind, "a.bin"),),
        types={_UNNAMED: "application/octet-stream"},
    )

    assert packages.open_package(data)


def test_counts_such_a_part_toward_the_xml_limit() -> None:
    """Checks that the size is limited before the part is parsed."""
    data = documents.docx(
        parts={_UNNAMED: b"<a>" + b" " * xml_reading.MAX_XML_BYTES + b"</a>"},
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


@pytest.mark.parametrize("target", ["#top", " #_Toc1", ""])
def test_accepts_a_link_to_a_place_in_the_document(target: str) -> None:
    """Checks the links that stay inside."""
    assert packages.open_package(documents.docx(links=(("hyperlink", target),)))


@pytest.mark.parametrize(
    ("target", "name"),
    [
        ("a.bin#x", "word/a.bin"),
        ("a.bin?x", "word/a.bin"),
        ("a.bin#/../x", "word/a.bin"),
        ("a%41.bin", "word/a%41.bin"),
        ("a%23.bin?x", "word/a%23.bin"),
    ],
)
def test_checks_the_part_that_libreoffice_reads(target: str, name: str) -> None:
    """Checks a target that LibreOffice reads as written, up to "#" or "?"."""
    data = documents.docx(
        parts={name: documents.part("numbering", _CHUNK)},
        links=(("numbering", target),),
        types={name: "application/octet-stream"},
    )

    _refuses(data, "imported file")


@pytest.mark.parametrize("namespace", ["urn:x", ""], ids=["other", "none"])
@pytest.mark.parametrize(
    ("kind", "body", "named"),
    [
        ("hyperlink", "<w:p/>", "link"),
        ("image", _section("headerReference"), "labelled"),
    ],
)
def test_judges_a_relationship_in_any_namespace(
    namespace: str, kind: str, body: str, named: str
) -> None:
    """Checks entries that LibreOffice reads whatever their namespace."""
    listed = documents.relationships((kind, "file:///a", "External"))
    data = documents.docx(
        body,
        parts={
            "word/_rels/document.xml.rels": listed.replace(
                "<Relationship Id", f'<Relationship xmlns="{namespace}" Id'
            )
        },
    )

    _refuses(data, "linked" if kind == "image" else named)
