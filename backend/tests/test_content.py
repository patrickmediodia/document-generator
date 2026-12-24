"""Tests which content of a Word package is refused.

Every address uses a reserved name that leads nowhere.
"""

import documents
import pytest

from app import api_models
from app import errors
from app.word import packages

Code = api_models.ErrorCode
_WEB = "https://example.invalid/a"
_CHART = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
_MS = "http://schemas.microsoft.com/office/"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships/"
_SVG = 'xmlns="http://www.w3.org/2000/svg"'
_VML = (
    'xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:o="urn:schemas-microsoft-com:office:office" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships"'
)


def _accepts(data: bytes) -> None:
    assert packages.open_package(data)


def _refuses(data: bytes, named: str) -> None:
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(data)
    assert caught.value.code == Code.UNSAFE_CONTENT
    assert named in caught.value.message
    assert "invalid" not in caught.value.message


def _link(kind: str, target: str, mode: str = "External") -> bytes:
    return documents.docx(links=((kind, target, mode),))


@pytest.mark.parametrize(
    "kind",
    [
        "styles",
        "settings",
        "fontTable",
        "font",
        "theme",
        "themeOverride",
        "numbering",
        "webSettings",
        "comments",
        "image",
        "chart",
        "chartUserShapes",
        "diagramData",
        "diagramLayout",
        "diagramQuickStyle",
        "diagramColors",
        "glossaryDocument",
        "customXml",
        "customXmlProps",
        "extended-properties",
        "custom-properties",
        "printerSettings",
        f"{_MS}2011/relationships/commentsExtended",
        f"{_MS}2016/09/relationships/commentsIds",
        f"{_MS}2018/08/relationships/commentsExtensible",
        f"{_MS}2011/relationships/people",
        f"{_MS}2011/relationships/chartStyle",
        f"{_MS}2011/relationships/chartColorStyle",
        f"{_MS}2014/relationships/chartEx",
        f"{_MS}2007/relationships/diagramDrawing",
        f"{_MS}2007/relationships/stylesWithEffects",
        f"{_MS}2007/relationships/hdphoto",
        f"{_MS}2007/relationships/customData",
        f"{_MS}2007/relationships/customDataProps",
        f"{_MS}2020/02/relationships/classificationlabels",
        f"{_PACKAGE}metadata/core-properties",
        f"{_PACKAGE}metadata/thumbnail",
        f"{_PACKAGE}digital-signature/origin",
        f"{_PACKAGE}digital-signature/signature",
        f"{_PACKAGE}digital-signature/certificate",
    ],
)
def test_accepts_the_listed_relationship_kinds(kind: str) -> None:
    """Checks the parts that ordinary documents have."""
    _accepts(_link(kind, "a.xml", "Internal"))


@pytest.mark.parametrize(
    "kind",
    [
        f"{_MS}2011/relationships/webextensiontaskpanes",
        f"{_MS}2011/relationships/webextension",
        f"{_MS}2006/relationships/keyMapCustomizations",
        f"{_MS}2006/relationships/ui/extensibility",
        "frame",
        "subDocument",
        "mailMergeSource",
        "recipientData",
        "somethingNew",
    ],
)
def test_refuses_other_relationship_kinds(kind: str) -> None:
    """Checks add-in panes, toolbars and kinds nobody knows."""
    _refuses(_link(kind, "a.xml", "Internal"), "add-in")


def test_refuses_linked_pictures() -> None:
    """Checks a listed kind that points outside."""
    _refuses(_link("image", _WEB), "linked picture")


@pytest.mark.parametrize(
    "target",
    [
        "file:///C:/Templates/a.dotx",
        "file:///C:\\Users\\a\\Normal.dotm",
        "C:\\Templates\\a%20b.dotx",
        "file:///home/a/a.dotx",
    ],
)
def test_accepts_a_template_on_a_local_drive(target: str) -> None:
    """Checks what Word records for the template a document came from."""
    _accepts(_link("attachedTemplate", target))


@pytest.mark.parametrize(
    "target",
    [
        _WEB,
        "\\\\server.invalid\\share\\a.dotx",
        "//server.invalid/share/a.dotx",
        "file://server.invalid/share/a.dotx",
        "file:////server.invalid/share/a.dotx",
        "file:///\\\\server.invalid\\share\\a.dotx",
        "file:///\\\\?\\UNC\\server.invalid\\a.dotx",
        "\\\\?\\C:\\a.dotx",
        "%5C%5Cserver.invalid%5Ca.dotx",
        "%255C%255Cserver.invalid%255Ca.dotx",
        "file:///C:/%2541.dotx",
        "file:///a.dotx",
        "a.dotx",
    ],
)
def test_refuses_a_template_elsewhere(target: str) -> None:
    """Checks web and network addresses, however they are written."""
    _refuses(_link("attachedTemplate", target), "template")


@pytest.mark.parametrize(
    "target",
    [
        _WEB,
        "http://example.invalid",
        "mailto:a@example.invalid",
        "tel:+1",
        "#a",
    ],
)
def test_accepts_web_email_phone_and_document_links(target: str) -> None:
    """Checks the links that are allowed."""
    _accepts(_link("hyperlink", target))


@pytest.mark.parametrize(
    "target",
    [
        "file:///C:/a.exe",
        "\\\\server.invalid\\share",
        "//server.invalid/share",
        "ms-word:ofe|u|https://example.invalid/a.docx",
        "search-ms:query=a",
        "javascript:alert(1)",
        "C:\\a.exe",
        "other.docx",
        "%66ile:///a",
    ],
)
def test_refuses_other_links(target: str) -> None:
    """Checks files, network shares and other schemes."""
    _refuses(_link("hyperlink", target), "link")


@pytest.mark.parametrize(
    "target", [_WEB, "file:///a", "//server.invalid/a", "%5C%5Cserver.invalid"]
)
def test_refuses_an_address_as_a_target_inside_the_file(target: str) -> None:
    """Checks a relationship that claims to point inside."""
    _refuses(_link("image", target, "Internal"), "linked")


def test_accepts_a_target_that_is_only_missing() -> None:
    """Checks a target inside the file that is not there."""
    _accepts(_link("image", "NULL", "Internal"))


def _simple(instruction: str) -> str:
    quoted = instruction.replace("&", "&amp;").replace('"', "&quot;")
    return f'<w:p><w:fldSimple w:instr="{quoted}"/></w:p>'


def _mark(kind: str) -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


def _code(text: str, element: str = "instrText") -> str:
    return f"<w:r><w:{element}>{text}</w:{element}></w:r>"


def _nested(before: str, inner: str, after: str) -> str:
    return "".join(
        (
            "<w:p>",
            _mark("begin"),
            _code(before),
            _mark("begin"),
            _code(inner),
            _mark("separate"),
            _mark("end"),
            _code(after),
            _mark("end"),
            "</w:p>",
        )
    )


_CODES = """
= ADDIN ADDRESSBLOCK ADVANCE ASK AUTHOR AUTONUM AUTONUMLGL AUTONUMOUT
AUTOTEXT AUTOTEXTLIST BARCODE BIBLIOGRAPHY CITATION COMMENTS COMPARE
CREATEDATE DATE DISPLAYBARCODE DOCPROPERTY DOCVARIABLE EDITTIME EQ
FILENAME FILESIZE FILLIN FORMCHECKBOX FORMDROPDOWN FORMTEXT GOTOBUTTON
GREETINGLINE HYPERLINK IF INDEX INFO KEYWORDS LASTSAVEDBY LISTNUM
MACROBUTTON MERGEBARCODE MERGEFIELD MERGEREC MERGESEQ NEXT NEXTIF
NOTEREF NUMCHARS NUMPAGES NUMWORDS PAGE PAGEREF PRINTDATE PRIVATE QUOTE
REF REVNUM SAVEDATE SECTION SECTIONPAGES SEQ SET SKIPIF STYLEREF SUBJECT
SYMBOL TA TC TEMPLATE TIME TITLE TOA TOC USERADDRESS USERINITIALS
USERNAME XE
"""


@pytest.mark.parametrize("name", _CODES.split())
def test_accepts_the_listed_field_codes(name: str) -> None:
    """Checks every standard field that stays in the document."""
    _accepts(documents.docx(_simple(f" {name.lower()} \\* MERGEFORMAT ")))


@pytest.mark.parametrize(
    "instruction",
    [
        " EMBED Excel.Sheet ",
        " CONTROL Forms.TextBox.1 ",
        " HTMLCONTROL Forms.HTML:Text.1 ",
        ' PRINT "a" ',
        " AUTOOPEN ",
        " INCLUDETEXT a ",
        " BookmarkName ",
        "",
        " PAGE9 ",
    ],
)
def test_refuses_field_codes_not_on_the_list(instruction: str) -> None:
    """Checks fetching, embedding, printing and unknown codes."""
    _refuses(documents.docx(_simple(instruction)), "field")


@pytest.mark.parametrize(
    "body",
    [
        _nested(" ", " QUOTE PAGE ", " "),
        _nested(" IN", " QUOTE CLUDEPICTURE ", ' "a" '),
        _nested(" REF", " QUOTE x ", " "),
        _nested(" HYPERLINK ", " QUOTE a ", " "),
        _nested(' HYPERLINK "file:', " QUOTE a ", '" '),
        _nested(' HYPERLINK "', " QUOTE https: ", '//example.invalid" '),
    ],
)
def test_refuses_codes_and_addresses_that_another_field_supplies(
    body: str,
) -> None:
    """Checks assembled field codes."""
    _refuses(documents.docx(body), "")


@pytest.mark.parametrize(
    "body",
    [
        _nested(" IF ", " MERGEFIELD a ", ' = 1 "b" "c" '),
        _nested(" =", " PAGE ", " - 1 "),
        _nested(' HYPERLINK "mailto:', " MERGEFIELD email ", '" '),
    ],
)
def test_accepts_fields_inside_the_arguments_of_fields(body: str) -> None:
    """Checks ordinary nested fields."""
    _accepts(documents.docx(body))


def test_checks_deleted_and_current_field_codes_apart() -> None:
    """Checks a tracked change that replaces a field's code."""
    body = "".join(
        (
            "<w:p>",
            _mark("begin"),
            _code(" PAGE ", "delInstrText"),
            _code(" INCLUDETEXT a "),
            _mark("end"),
            "</w:p>",
        )
    )

    _refuses(documents.docx(body), "field")


@pytest.mark.parametrize(
    "instruction",
    [
        ' HYPERLINK "https://example.invalid/a" ',
        ' HYPERLINK \\l "_Toc1" ',
        ' HYPERLINK "https://example.invalid" \\o "file: tip" \\t "_blank" ',
        " HYPERLINK mailto:a@example.invalid \\n ",
    ],
)
def test_accepts_allowed_addresses_in_link_fields(instruction: str) -> None:
    """Checks the link rule on field codes."""
    _accepts(documents.docx(_simple(instruction)))


@pytest.mark.parametrize(
    "instruction",
    [
        ' HYPERLINK "file:///C:/a.exe" ',
        ' HYPERLINK "\\\\\\\\server.invalid\\\\share" ',
        " HYPERLINK \\\\\\\\server.invalid\\\\share ",
        ' HYPERLINK \\n "file:///a" ',
        ' HYPERLINK "https://example.invalid" "file:///a" ',
        ' hyperlink "ms-word:a" \\l "b" ',
    ],
)
def test_refuses_other_addresses_in_link_fields(instruction: str) -> None:
    """Checks files, shares and schemes in field codes."""
    _refuses(documents.docx(_simple(instruction)), "link")


def _settings(content: str) -> bytes:
    return documents.docx(
        parts={"word/settings.xml": documents.part("settings", content)}
    )


@pytest.mark.parametrize(
    "source", ["query", "connectString", "dataSource", "headerSource", "odso"]
)
def test_refuses_a_mail_merge_data_source(source: str) -> None:
    """Checks a mail merge that reads from somewhere."""
    content = f"<w:mailMerge><w:{source}/></w:mailMerge>"

    _refuses(_settings(content), "mail merge")


def test_accepts_a_mail_merge_without_a_data_source() -> None:
    """Checks the document kind alone."""
    _accepts(
        _settings(
            '<w:mailMerge><w:mainDocumentType w:val="formLetters"/>'
            "</w:mailMerge>"
        )
    )


def _vml_body(shape: str) -> bytes:
    pict = f"<w:pict {_VML}>{shape}</w:pict>"
    return documents.docx(f"<w:p><w:r>{pict}</w:r></w:p>")


def _vml_part(shape: str) -> bytes:
    return documents.docx(
        parts={"word/vmlDrawing1.vml": f"<xml {_VML}>{shape}</xml>"}
    )


def _svg(content: str, name: str = "word/media/a.svg") -> bytes:
    return documents.docx(
        parts={name: f"<svg {_SVG} xmlns:x='urn:x'>{content}</svg>"}
    )


@pytest.mark.parametrize(
    "data",
    [
        _vml_body('<v:shape href="#a"><v:imagedata r:id="r1"/></v:shape>'),
        _vml_body('<v:imagedata r:href="r1" o:title="a"/>'),
        _vml_part('<v:shape type="#_x0000_t75"/>'),
        _svg('<use href="#a"/><rect fill="url(#g)"/>'),
        _svg('<image href="data:image/png;base64,AAAA"/>'),
        _svg("<style>.a { fill: url('#g'); }</style>"),
    ],
)
def test_accepts_drawings_that_point_inside_the_document(data: bytes) -> None:
    """Checks VML and SVG references that stay inside."""
    _accepts(data)


@pytest.mark.parametrize(
    "data",
    [
        _vml_body(f'<v:imagedata src="{_WEB}"/>'),
        _vml_body(f'<v:shape href="{_WEB}"/>'),
        _vml_body(f'<v:imagedata o:href="{_WEB}"/>'),
        _vml_body('<v:fill src="a.png"/>'),
        _vml_part(f'<v:shape href="{_WEB}"/>'),
        _vml_part(f'<img src="{_WEB}"/>'),
        _svg(f'<image href="{_WEB}"/>'),
        _svg(f'<image href="{_WEB}"/>', name="word/media/a.SVG"),
        _svg(
            f'<image xmlns:l="http://www.w3.org/1999/xlink" l:href="{_WEB}"/>'
        ),
        _svg(f'<x:img src="{_WEB}"/>'),
        _svg(f'<rect fill="url({_WEB}#g)"/>'),
        _svg(f"<rect style=\"fill: URL( '{_WEB}' )\"/>"),
        _svg(f'<style>@import "{_WEB}";</style>'),
        _svg("<style>a { fill: u\\72l(a); }</style>"),
        _svg(f'<g xml:base="{_WEB}"><use href="#a"/></g>'),
        _svg('<image href="data:image/svg+xml;base64,AAAA"/>'),
        documents.docx(
            parts={
                "word/media/a.svg": (
                    f'<?xml-stylesheet href="{_WEB}"?><svg {_SVG}/>'
                )
            }
        ),
    ],
)
def test_refuses_drawings_that_point_outside(data: bytes) -> None:
    """Checks VML and SVG references that leave the document."""
    _refuses(data, "drawing")


def _chart(parts: dict[str, str]) -> bytes:
    workbook = documents.archive({"xl/workbook.xml": "<workbook/>", **parts})
    return documents.docx(
        parts={
            "word/charts/chart1.xml": "<chart/>",
            "word/charts/_rels/chart1.xml.rels": documents.relationships(
                ("package", "../embeddings/a.xlsx")
            ),
            "word/embeddings/a.xlsx": workbook,
        },
        links=(("chart", "charts/chart1.xml"),),
        types={"word/charts/chart1.xml": _CHART},
    )


def _rels(kind: str, target: str, mode: str = "Internal") -> dict[str, str]:
    return {
        "xl/_rels/workbook.xml.rels": documents.relationships(
            (kind, target, mode)
        )
    }


def test_accepts_an_ordinary_chart_workbook_with_a_web_link() -> None:
    """Checks sheets, styles and a hyperlink in a cell."""
    _accepts(_chart(_rels("worksheet", "worksheets/sheet1.xml")))
    _accepts(_chart(_rels("hyperlink", _WEB, "External")))


@pytest.mark.parametrize(
    "parts",
    [
        _rels("externalLinkPath", "file:///a.xlsx", "External"),
        _rels("externalLink", "externalLinks/externalLink1.xml"),
        _rels("connections", "c.xml"),
        _rels("queryTable", "q.xml"),
        _rels("oleObject", "o.bin"),
        _rels("package", "p.xlsx"),
        _rels("control", "c.bin"),
        _rels("image", _WEB),
        _rels("hyperlink", "file:///a", "External"),
        {"xl/externalLinks/externalLink1.xml": "<a/>"},
        {"xl/connections.xml": "<a/>"},
        {"xl/embeddings/oleObject1.bin": "a"},
        {"xl/activeX/activeX1.xml": "<a/>"},
        {"xl/queryTables/queryTable1.xml": "<a/>"},
    ],
)
def test_refuses_a_chart_workbook_that_reaches_outside(
    parts: dict[str, str],
) -> None:
    """Checks outside links, data connections and embedded objects."""
    _refuses(_chart(parts), "workbook")


def test_refuses_a_chart_workbook_declared_as_macro_enabled() -> None:
    """Checks a workbook's content types."""
    types = documents.content_types(
        {"xl/workbook.xml": "application/vnd.ms-excel.sheet.macroEnabled.main"}
    )

    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(_chart({"[Content_Types].xml": types}))

    assert caught.value.code == Code.CONTAINS_MACROS


def test_limits_the_expanded_size_of_a_chart_workbook() -> None:
    """Checks the limit at its edge."""
    used = len("<workbook/>")
    assert packages.MAX_WORKBOOK_BYTES == 10 * 1024 * 1024
    limit = packages.MAX_WORKBOOK_BYTES - used

    _accepts(_chart({"a.bin": "a" * limit}))
    with pytest.raises(errors.RefusedError) as caught:
        packages.open_package(_chart({"a.bin": "a" * (limit + 1)}))

    assert caught.value.code == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize(
    "kind", ["oleObject", "control", "activeXControlBinary", "aFChunk"]
)
@pytest.mark.parametrize("mode", ["Internal", "External"])
def test_names_embedded_objects(kind: str, mode: str) -> None:
    """Checks that the advice names what to remove."""
    _refuses(_link(kind, "a.bin", mode), "embedded object")
