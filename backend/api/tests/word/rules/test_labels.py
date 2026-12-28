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

    _refuses(data, "imported file")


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


# Each leads one reader or another to a different part, or can.
_UNPLAIN = [
    "x//../h.bin",
    "x/.//../h.bin",
    "x//./../h.bin",
    "x/y//../../h.bin",
    "x//y/../../h.bin",
    "x/y/..//../h.bin",
    "x/../h.bin",
    "./h.bin",
    ".//h.bin",
    "h.bin/",
    "h.bin/.",
    "../../h.bin",
    "/word/x/../h.bin",
    "..\\word\\h.bin",
    "h.bin#x",
    "h.bin?x",
    "h%2Ebin",
    "h%41.bin",
    "h .bin",
    "h.bin&#9;",
    "h\u00e9.bin",
    "h.bin;x",
    "",
    "_rels/h.bin",
    "x/_RELS/h.bin",
    "x/_rels",
]


def _found_by(way: str, target: str) -> bytes:
    """Builds a document that reaches a part by one of the ways there are.

    Returns:
        The package's bytes.
    """
    if way == "main":
        return documents.archive(
            {
                "[Content_Types].xml": documents.content_types(
                    {"word/h.bin": documents.MAIN}
                ),
                "_rels/.rels": documents.relationships(
                    ("officeDocument", f"word/{target}")
                ),
                "word/h.bin": documents.part("document", "<w:body/>"),
            }
        )
    kind = {"header": "header", "footnotes": "footnotes", "type": "numbering"}
    return documents.docx(
        parts={"word/h.bin": documents.part("hdr", "<w:p/>")},
        links=((kind[way], target),),
    )


@pytest.mark.parametrize("way", ["header", "main", "footnotes", "type"])
@pytest.mark.parametrize("target", _UNPLAIN)
def test_refuses_a_target_that_is_not_written_plainly(
    way: str, target: str
) -> None:
    """Checks that only a target read alike by every program is followed."""
    with pytest.raises(errors.RefusedError):
        packages.open_package(_found_by(way, target))


@pytest.mark.parametrize("kind", ["image", "comments", "numbering"])
@pytest.mark.parametrize(
    "target",
    [
        "x//../h.bin",
        "x/../h.bin",
        "./h.bin",
        "../../h.bin",
        "h.bin#x",
    ],
)
def test_names_an_unplain_target_as_the_reason(kind: str, target: str) -> None:
    """Checks the message, with a part that nothing else refuses."""
    data = documents.docx(links=((kind, target),))

    _refuses(data, "labelled")


@pytest.mark.parametrize("kind", ["comments", "numbering"])
def test_names_a_folder_for_relationships_as_the_reason(kind: str) -> None:
    """Checks a name that LibreOffice reads no part through."""
    data = documents.docx(links=((kind, "x/_rels/h.bin"),))

    _refuses(data, "labelled")


@pytest.mark.parametrize(
    ("kind", "target"),
    [
        ("numbering", "/word/a_b-1.xml"),
        ("customXml", "../customXml/item1.xml"),
        ("image", "media/%C3%BC%201.png"),
        ("image", "/word/media/a.png"),
        ("image", "../NULL"),
    ],
)
def test_accepts_a_plainly_written_target(kind: str, target: str) -> None:
    """Checks the spellings that documents use."""
    assert packages.open_package(documents.docx(links=((kind, target),)))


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


@pytest.mark.parametrize(
    "name",
    [
        "word//h.bin",
        "word///h.bin",
        "/word/h.bin",
        "./word/h.bin",
        "word/x/../h.bin",
        "word\\h.bin",
    ],
)
def test_refuses_an_entry_whose_name_is_not_plain(name: str) -> None:
    """Checks names that a program could take for another part's."""
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(documents.docx(parts={name: "<a/>"}))
    assert caught.value.code == Code.DAMAGED_FILE


def test_accepts_an_entry_for_a_folder() -> None:
    """Checks the entries that some programs add for folders."""
    assert packages.open_package(documents.docx(parts={"word/": b""}))
