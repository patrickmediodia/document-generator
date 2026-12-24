"""Tests which content of a Word package is refused.

Every address uses a reserved name that leads nowhere.
"""

import documents
import pytest

from app import api_models
from app import errors
from app.word import packages
from app.word.rules import workbooks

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
        f"{_MS}2019/05/relationships/documenttasks",
        f"{_MS}2020/10/relationships/intelligence",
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
        "PRINT",
        " \u017fet a ",
        " PAGE9 ",
    ],
)
def test_refuses_field_codes_not_on_the_list(instruction: str) -> None:
    """Checks fetching, embedding, printing and unknown codes."""
    _refuses(documents.docx(_simple(instruction)), "field")


def test_accepts_a_field_with_no_code() -> None:
    """Checks a field that runs nothing."""
    _accepts(documents.docx(_simple(" ")))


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
            '<w:del w:id="1">',
            _code(" PAGE ", "delInstrText"),
            "</w:del>",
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


@pytest.mark.parametrize(
    "instruction",
    [
        ' HYPERLINK\t\\o "a\xa0tip"\n"https://example.invalid/a" ',
        ' HYPERLINK "https://example.invalid/a\u2003b" ',
        ' HYPERLINK "https://example.invalid/a" \\o "a\\\xa0b" ',
        " DATE\xa0\\@\u2003yyyy ",
    ],
)
def test_accepts_unusual_spaces_outside_the_words_of_a_link(
    instruction: str,
) -> None:
    """Checks quoted arguments, and fields that are not links."""
    _accepts(documents.docx(_field(_code(instruction))))


@pytest.mark.parametrize(
    "instruction",
    [
        ' HYPERLINK \\o\xa0"file:///a" ',
        ' HYPERLINK\u3000"https://example.invalid/a" ',
        ' HYPERLINK \u2003"https://example.invalid/a" ',
        " HYPERLINK https://example.invalid/a\x85",
        ' HYPERLINK \\l\u2028"a" ',
        ' HYPERLINK \\o \\\u202f "https://example.invalid/a" ',
        ' HYPERLINK "https://example.invalid/a"\xa0',
    ],
)
def test_refuses_unusual_spaces_between_the_words_of_a_link(
    instruction: str,
) -> None:
    """Checks spaces that Word could read as part of an argument."""
    _refuses(documents.docx(_field(_code(instruction))), "link")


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
    assert workbooks.MAX_WORKBOOK_BYTES == 10 * 1024 * 1024
    limit = workbooks.MAX_WORKBOOK_BYTES - used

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


_MC = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
_FETCH = ' INCLUDEPICTURE "https://example.invalid/a.png" '
_PAGE = _code(" PAGE ")
_M = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


def _paragraph(*content: str) -> str:
    return "".join(("<w:p>", *content, "</w:p>"))


def _field(*content: str) -> str:
    return _paragraph(_mark("begin"), *content, _mark("end"))


def _run(text: str) -> str:
    return f"<w:r><w:t>{text}</w:t></w:r>"


def _branches(choice: str, fallback: str) -> str:
    return (
        f'<mc:AlternateContent {_MC} xmlns:x="urn:x">'
        f'<mc:Choice Requires="x">{choice}</mc:Choice>'
        f"<mc:Fallback>{fallback}</mc:Fallback></mc:AlternateContent>"
    )


def _tracked(kind: str, content: str) -> str:
    return f'<w:{kind} w:id="1" w:author="a">{content}</w:{kind}>'


def _ignored(content: str) -> str:
    return f'<x:a {_MC} xmlns:x="urn:x" mc:Ignorable="x">{content}</x:a>'


def _text_box(content: str) -> str:
    inside = f"<w:txbxContent>{content}</w:txbxContent>"
    return _paragraph(
        "<w:r>",
        _branches(
            f"<w:drawing><x:shape>{inside}</x:shape></w:drawing>",
            f"<w:pict><x:shape>{inside}</x:shape></w:pict>",
        ),
        "</w:r>",
    )


def _in_math(content: str) -> str:
    return (
        '<m:oMath xmlns:m="http://schemas.openxmlformats.org/'
        f'officeDocument/2006/math"><m:r>{content}</m:r></m:oMath>'
    )


def _in_run_branches(content: str) -> str:
    return "".join(("<w:r>", _branches(content, content), "</w:r>"))


def _unwrapped(content: str) -> str:
    """A wrapper that a reader is told to look through.

    Returns:
        The wrapper in a run.
    """
    return (
        f'<w:r><x:a {_MC} xmlns:x="urn:x" mc:Ignorable="x" '
        f'mc:ProcessContent="x:a">{content}</x:a></w:r>'
    )


_TEXT = f"<w:t>{_FETCH}</w:t>"
_PLACES = {
    "math text": _in_math(f"<m:t>{_FETCH}</m:t>"),
    "text in a math run": _in_math(_TEXT),
    "text in a branch inside a run": _in_run_branches(_TEXT),
    "text in a wrapper inside a run": _unwrapped(_TEXT),
    "text in another namespace's properties": (
        f'<x:aPr xmlns:x="urn:x">{_TEXT}</x:aPr>'
    ),
}


def _left_by_a_change(kind: str, content: str) -> str:
    """A nested field whose marks a change removes, around some content.

    Returns:
        The paragraph.
    """
    code = "delInstrText" if kind == "del" else "instrText"
    inner = _code(" DATE ", code) + _mark("separate")
    return _field(
        _tracked(kind, _code(" PAGE ", code) + _mark("begin") + inner),
        content,
        _tracked(kind, _mark("end")),
        _PAGE,
    )


_UNREAD = {
    **{f"{name} in a code": _field(at, _PAGE) for name, at in _PLACES.items()},
    "math text that accepting leaves": _left_by_a_change(
        "del", _PLACES["math text"]
    ),
    "math text that rejecting leaves": _left_by_a_change(
        "ins", _PLACES["math text"]
    ),
    "a branch's text that rejecting leaves": _left_by_a_change(
        "ins", _PLACES["text in a branch inside a run"]
    ),
    "a tab in a branch inside a run": _field(
        _code("PRINT"), _in_run_branches("<w:tab/>"), _code("DATE")
    ),
    "a symbol in a math run": _field(
        _code("PA"), _in_math('<w:sym w:char="0047"/>'), _code("GE")
    ),
    "an emoji as Word saves it": _field(
        _code(" PA"),
        _in_run_branches(
            '<e:symEx xmlns:e="urn:x" e:char="1F600"/>',
        ),
        _code("GE "),
    ),
    "a content control": _field(
        f"<w:sdt><w:sdtContent>{_PAGE}</w:sdtContent></w:sdt>"
    ),
    "a drawing": _field(_PAGE, "<w:r><w:drawing/></w:r>"),
    "an unknown element": _field(_PAGE, '<x:a xmlns:x="urn:x"/>'),
    "an unknown word element named like properties": _field(
        _PAGE, "<w:r><w:aPr><w:tab/></w:aPr></w:r>"
    ),
    "an unknown word element": _field(_PAGE, "<w:r><w:unknown/></w:r>"),
    "letters between elements": _field(_PAGE, f"<w:r/>{_FETCH}"),
    "letters inside a run": _field(f"<w:r>{_FETCH}</w:r>", _PAGE),
    "letters inside a marker": _field(
        f'<w:proofErr w:type="spellStart">{_FETCH}</w:proofErr>', _PAGE
    ),
    "letters inside properties": _field(
        f"<w:r><w:rPr>{_TEXT}</w:rPr></w:r>", _PAGE
    ),
    "letters after a change that rejecting removes": _field(
        _PAGE, _tracked("ins", _mark("separate")) + _FETCH
    ),
    "letters inside elements in a field's data": _field(
        f"<w:fldData>{_TEXT}</w:fldData>", _PAGE
    ),
    "letters directly in a simple field": _field(
        _code(" IF "), f'<w:fldSimple w:instr=" PAGE ">{_FETCH}</w:fldSimple>'
    ),
    "a space that XML does not ignore between elements": _field(
        _PAGE, "<w:r/>\xa0"
    ),
    "letters after a comment": _field(_PAGE, f"<!-- a -->{_FETCH}"),
    "letters inside a tab": _field(
        f"<w:r><w:tab>{_FETCH}</w:tab></w:r>", _PAGE
    ),
}


@pytest.mark.parametrize("body", _UNREAD.values(), ids=_UNREAD.keys())
def test_refuses_what_is_not_listed_inside_a_code(body: str) -> None:
    """Checks content that could be part of a code, wherever it stands."""
    _refuses(documents.docx(body), "field")


def test_keeps_changes_apart_around_a_run_with_a_marker() -> None:
    """Checks that changes on each side of a run are judged apart."""
    begun = _mark("begin") + _code(" PAGE ") + _mark("separate")
    body = _paragraph(
        _tracked("ins", begun),
        '<w:r><w:commentReference w:id="1"/></w:r>',
        _tracked("ins", _mark("end")),
    )

    _refuses(documents.docx(body), "field")


def _equation(content: str) -> str:
    return f"<m:oMath {_M}>{content}</m:oMath>"


def _math_run(content: str) -> str:
    return _equation(f"<m:r>{content}</m:r>")


# What a reader can see, or Word can draw, between two changes by one author.
_BETWEEN = {
    "a symbol in a math run": _math_run('<w:sym w:char="F061"/>'),
    "a hyphen in a math run": _math_run("<w:noBreakHyphen/>"),
    "a drawing in a math run": _math_run("<w:drawing/>"),
    "a footnote in a math run": _math_run('<w:footnoteReference w:id="1"/>'),
    "a comment in a math run": _math_run('<w:commentReference w:id="1"/>'),
    "an empty radical": _equation("<m:rad><m:deg/><m:e/></m:rad>"),
    "empty parentheses": _equation("<m:d><m:e/></m:d>"),
    "a radical that another change marks": _equation(
        '<m:rad><m:radPr><m:ctrlPr><w:ins w:id="9" w:author="b"/>'
        "</m:ctrlPr></m:radPr></m:rad>"
    ),
    "an empty argument": _equation("<m:e/>"),
    "an empty content control": "<w:sdt><w:sdtContent/></w:sdt>",
    "a content control with no content": "<w:sdt><w:sdtPr/></w:sdt>",
    "a content control with an empty run": (
        "<w:sdt><w:sdtContent><w:r><w:rPr/></w:r></w:sdtContent></w:sdt>"
    ),
    "a content control with only inserted empty text": (
        "<w:sdt><w:sdtContent>"
        + _tracked("ins", "<w:r><w:t/></w:r>")
        + "</w:sdtContent></w:sdt>"
    ),
    "a content control with only an inserted page break mark": (
        "<w:sdt><w:sdtContent>"
        + _tracked("ins", "<w:r><w:lastRenderedPageBreak/></w:r>")
        + "</w:sdtContent></w:sdt>"
    ),
    "text": _run("a"),
}


@pytest.mark.parametrize("between", _BETWEEN.values(), ids=_BETWEEN.keys())
def test_keeps_changes_apart_around_what_stands_between_them(
    between: str,
) -> None:
    """Checks that rejecting one of two insertions alone is judged."""
    body = _paragraph(
        _tracked("ins", _mark("begin") + _PAGE + _mark("separate")),
        between,
        _tracked("ins", _mark("end")),
    )

    _refuses(documents.docx(body), "field")


def test_refuses_a_link_that_rejecting_one_of_two_insertions_leaves() -> None:
    """Checks a file link between changes that a symbol keeps apart."""
    nested = _mark("begin") + _code(" PAGE ") + _mark("separate")
    body = _paragraph(
        _mark("begin"),
        _code(" HYPERLINK \\l "),
        nested,
        _tracked("ins", _mark("end") + _code(' \\o "') + nested),
        _BETWEEN["a symbol in a math run"],
        _tracked("ins", _mark("end") + _code(" file:x ") + nested),
        _mark("end"),
        _code('"'),
        _mark("end"),
    )

    _refuses(documents.docx(body), "link")


def _blank(text: str, tag: str = "t") -> str:
    return f"<w:r><w:{tag}>{text}</w:{tag}></w:r>"


# A space written as ordinary text, which reaches the words of a link.
_ORDINARY_SPACES = {
    "before a switch's value": _field(
        _code(" HYPERLINK \\o "), _blank("\xa0"), _code('"file:///a"')
    ),
    "after the code": _field(
        _code(" HYPERLINK"), _blank("\u3000"), _code('"https://a.invalid"')
    ),
    "in math text": _field(
        _code(" HYPERLINK \\o "),
        _math_run("<m:t>\xa0</m:t>"),
        _code('"file:///a"'),
    ),
    "within an address": _field(
        _code(" HYPERLINK https://a.invalid"),
        _blank("\u2003"),
        _code("\\o x"),
    ),
    "in deleted text": _field(
        _code(" HYPERLINK \\o "),
        _tracked("del", _blank("\xa0", "delText")),
        _code('"file:///a"'),
    ),
    "among ordinary spaces": _field(
        _code(" HYPERLINK \\o "), _blank(" \xa0 "), _code('"file:///a"')
    ),
}


@pytest.mark.parametrize(
    "body", _ORDINARY_SPACES.values(), ids=_ORDINARY_SPACES.keys()
)
def test_refuses_unusual_spaces_written_as_ordinary_text(body: str) -> None:
    """Checks that the space itself is read, wherever it is written."""
    _refuses(documents.docx(body), "link")


def test_accepts_an_ordinary_space_written_as_ordinary_text() -> None:
    """Checks that it parts the words of a link."""
    body = _field(
        _code(" HYPERLINK"), _blank(" "), _code('"https://a.invalid"')
    )

    _accepts(documents.docx(body))


_MARKERS = (
    '<w:bookmarkStart w:id="0" w:name="a"/><w:proofErr w:type="spellStart"/>'
    '<w:commentRangeStart w:id="1"/><w:permStart w:id="2"/>'
    "<w:r><w:rPr><w:b/></w:rPr><w:lastRenderedPageBreak/></w:r>"
    '<w:r><w:commentReference w:id="1"/></w:r>'
    '<w:moveFromRangeStart w:id="3"/><w:bookmarkEnd w:id="0"/>'
)


def test_accepts_listed_content_inside_a_code() -> None:
    """Checks what Word writes among the pieces of a code."""
    data = documents.docx(
        _field(
            _code(" MERGEFIELD"),
            _MARKERS,
            _code(" a "),
        )
        + _paragraph(
            '<w:r><w:fldChar w:fldCharType="begin"><w:ffData>'
            '<w:name w:val="a"/></w:ffData></w:fldChar></w:r>',
            _code(" FORMTEXT "),
            _mark("end"),
        )
        + _paragraph(
            '<w:r><w:fldChar w:fldCharType="begin"><w:fldData>AAAA'
            "</w:fldData></w:fldChar></w:r>",
            _code(" ADDIN a "),
            _mark("end"),
        )
    )

    _accepts(data)


@pytest.mark.parametrize("content", _PLACES.values(), ids=_PLACES.keys())
def test_accepts_the_same_content_outside_a_code(content: str) -> None:
    """Checks that the list applies to codes only."""
    _accepts(documents.docx(_paragraph(content)))


_HIDDEN = {
    "a branch supplies the name": _field(
        _branches(_PAGE, _code(_FETCH)),
    ),
    "branches begin the field": _paragraph(
        _branches(_mark("begin") + _PAGE, _mark("begin")),
        _code(_FETCH),
        _mark("end"),
    ),
    "a field in a branch supplies the name": _field(
        _branches(_mark("begin") + _code(" QUOTE a ") + _mark("end"), ""),
        _PAGE,
    ),
    "an ignored element supplies the name": _field(
        _ignored(_PAGE), _code(_FETCH)
    ),
    "an ignored element ends the field": _paragraph(
        _mark("begin"),
        _ignored(_PAGE + _mark("end")),
        _code(_FETCH),
        _mark("end"),
    ),
    "an ignored element inside a run": _field(
        "".join(
            ("<w:r>", _ignored("<w:instrText> PAGE </w:instrText>"), "</w:r>")
        ),
        _code(_FETCH),
    ),
    "properties supply the name": _field(
        f"<w:pPr>{_PAGE}</w:pPr>", _code(_FETCH)
    ),
    "a simple field supplies the name": _field(
        f'<w:fldSimple w:instr=" QUOTE a ">{_PAGE}</w:fldSimple>',
        _code(_FETCH),
    ),
    "an insertion hides the code": _field(
        _tracked("ins", _PAGE), _code(_FETCH)
    ),
    "moved text hides the code": _field(
        _tracked("moveTo", _PAGE), _code(_FETCH)
    ),
    "one change of two is accepted": _field(
        _tracked("del", _code(" PAGE ", "delInstrText")),
        _tracked("ins", _PAGE),
        _code(_FETCH),
    ),
    "one change inside another": _field(
        _tracked("ins", _tracked("del", _code(" PAGE ", "delInstrText"))),
        _code(_FETCH),
    ),
    "an inserted table row hides the code": "".join(
        (
            "<w:tbl><w:tr><w:tc>",
            _paragraph(_mark("begin")),
            '</w:tc></w:tr><w:tr><w:trPr><w:ins w:id="1"/></w:trPr><w:tc>',
            _paragraph(_PAGE),
            "</w:tc></w:tr><w:tr><w:tc>",
            _paragraph(_code(_FETCH), _mark("end")),
            "</w:tc></w:tr></w:tbl>",
        )
    ),
    "a second mark on the text": _field(
        f'<w:r><w:instrText w:fldCharType="begin">{_FETCH}</w:instrText></w:r>'
    ),
    "a stray mark hides text between insertions": _field(
        _tracked("ins", _PAGE),
        f'<w:r><w:instrText w:fldCharType="begin">{_FETCH}</w:instrText></w:r>',
        _tracked("ins", _PAGE),
    ),
    "ordinary text after a comment in the code": _field(
        f"<w:r><w:t><!--a-->{_FETCH}</w:t></w:r>", _PAGE
    ),
    "a switch before the code that one choice shows": _field(
        _tracked("ins", _PAGE), _code("\\\\x" + _FETCH)
    ),
    "a field straight in alternate content": _paragraph(
        f'<mc:AlternateContent {_MC}><w:fldSimple w:instr=" PAGE "/>'
        "</mc:AlternateContent>"
    ),
    "text after the result starts": _field(
        _code(" PRINT"), _mark("separate"), _code("DATE ")
    ),
    "ordinary text in the code": _field(
        f"<w:r><w:t>{_FETCH}</w:t></w:r>", _PAGE
    ),
    "ordinary text in a branch in the code": _field(
        _branches(f"<w:r><w:t>{_FETCH}</w:t></w:r>", ""), _PAGE
    ),
    "a comment splits the code": _field(_code(" REF<!--b-->X a ")),
    "a nested field that accepting removes": _field(
        _tracked(
            "del",
            _code(" PAGE ", "delInstrText")
            + _mark("begin")
            + _code(" DATE ", "delInstrText")
            + _mark("separate"),
        ),
        _run(_FETCH),
        _tracked("del", _mark("end")),
        _PAGE,
    ),
    "a nested field that rejecting removes": _field(
        _tracked(
            "ins",
            _PAGE + _mark("begin") + _code(" DATE ") + _mark("separate"),
        ),
        _run(_FETCH),
        _tracked("ins", _mark("end")),
        _PAGE,
    ),
    "result text between three insertions": _paragraph(
        _tracked("ins", _mark("begin") + _PAGE + _mark("separate")),
        _run(_FETCH),
        _tracked("ins", _mark("end")),
    ),
    "a tab that keeps two words apart": _field(
        _code("PRINT"), "<w:r><w:tab/></w:r>", _code("DATE")
    ),
    "a line break that keeps two words apart": _field(
        _code("PRINT"), "<w:r><w:br/></w:r>", _code("DATE")
    ),
    "a paragraph end that keeps two words apart": _paragraph(
        _mark("begin"), _code("PRINT")
    )
    + _paragraph(_code("DATE"), _mark("end")),
    "blank text that keeps two words apart": _field(
        _code("PRINT"), _run(" "), _code("DATE")
    ),
    "an instruction outside a field": _paragraph(_PAGE),
    "a field in a field's own data": _paragraph(
        '<w:fldData><w:fldSimple w:instr=" PAGE "/></w:fldData>'
    ),
    "a field in properties": _paragraph(
        '<w:pPr><w:fldSimple w:instr=" PAGE "/></w:pPr>'
    ),
    "an element inside an instruction": _field(
        "<w:r><w:instrText> PAGE <w:t/></w:instrText></w:r>"
    ),
    "a symbol in a code": _field(
        _code("PA"), '<w:r><w:sym w:char="0047"/></w:r>', _code("GE")
    ),
    "a field that begins in a text box and ends outside it": _paragraph(
        _text_box(_paragraph(_mark("begin"), _PAGE)), _mark("end")
    ),
    "a field with no alternative for older readers": _field(
        f'<mc:AlternateContent {_MC}><mc:Choice Requires="x">{_PAGE}'
        "</mc:Choice></mc:AlternateContent>",
        _code(_FETCH),
    ),
    "an unknown mark": _paragraph(_mark("begin"), _PAGE, _mark("stop")),
    "a field that begins in a branch and ends outside": _paragraph(
        _branches(_mark("begin") + _PAGE, ""), _mark("end")
    ),
    "a field that a change would halve": _paragraph(
        _tracked("ins", _mark("begin") + _PAGE), _mark("end")
    ),
    "deleted text outside a deletion": _field(_code(" PAGE ", "delInstrText")),
    "a nested field left first by one choice": _field(
        _tracked("del", _code(" IF ", "delInstrText")),
        _tracked("ins", _code(" IF ")),
        _mark("begin") + _code(" PAGE ") + _mark("end"),
    ),
    "a field that never ends": _paragraph(_mark("begin"), _PAGE),
    "a field that never begins": _paragraph(_PAGE, _mark("end")),
    "another namespace": (
        '<s:p xmlns:s="http://purl.oclc.org/ooxml/wordprocessingml/main">'
        '<s:fldSimple s:instr=" PAGE "/></s:p>'
    ),
}


@pytest.mark.parametrize("body", _HIDDEN.values(), ids=_HIDDEN.keys())
def test_refuses_fields_that_word_could_read_otherwise(body: str) -> None:
    """Checks hidden codes, and field elements where Word writes none."""
    _refuses(documents.docx(body), "field")


_NUMBERED = _field(_PAGE, _mark("separate"))
_DELETED_PAGE = _tracked("del", _code(" PAGE ", "delInstrText"))
_ORDINARY = {
    "fields in a text box": _text_box(_NUMBERED),
    "a text box inside a field's result": _paragraph(
        _mark("begin"), _PAGE, _mark("separate")
    )
    + _text_box(_NUMBERED)
    + _paragraph(_mark("end")),
    "a switch removed": _field(
        _code(" MERGEFIELD a "),
        _tracked("del", _code("\\* Upper ", "delInstrText")),
    ),
    "a code replaced": _field(
        _DELETED_PAGE,
        _tracked("ins", _code(" NUMPAGES ")),
        _code("\\* Arabic "),
    ),
    "an address replaced": _field(
        _code(' HYPERLINK "'),
        _tracked("del", _code("https://a.invalid", "delInstrText")),
        _tracked("ins", _code("https://b.invalid")),
        _code('" '),
    ),
    "a field inserted": _paragraph(
        _tracked("ins", _mark("begin") + _PAGE + _mark("end"))
    ),
    "a field deleted": _paragraph(
        _tracked(
            "del",
            _mark("begin") + _code(" PAGE ", "delInstrText") + _mark("end"),
        )
    ),
    "a field in a deleted text box": _paragraph(
        _tracked("del", _text_box(_NUMBERED))
    ),
    "a result that starts in a later paragraph": _paragraph(
        _mark("begin"), _code(" TOC ")
    )
    + _paragraph(_mark("separate"), "<w:r><w:t>a</w:t></w:r>")
    + _paragraph(_mark("end")),
    "a simple field inside a field's instruction": _field(
        _code(" IF "),
        '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>',
    ),
    "a deleted field whose code is in two deletions": _paragraph(
        _tracked("del", _mark("begin") + _code(" PA", "delInstrText")),
        _tracked("del", _code("GE ", "delInstrText") + _mark("end")),
    ),
    "a code typed into an inserted field as two insertions": _paragraph(
        _tracked("ins", _mark("begin")),
        _tracked("ins", _code(" PA")),
        _tracked("ins", _code("GE ")),
        _tracked("ins", _mark("end")),
    ),
    "a deleted field across paragraphs": "".join(
        (
            '<w:p><w:pPr><w:rPr><w:del w:id="2" w:author="a"/></w:rPr></w:pPr>',
            _tracked("del", _mark("begin") + _code(" TOC ", "delInstrText")),
            "</w:p>",
            _paragraph(_tracked("del", _mark("separate") + _mark("end"))),
        )
    ),
    "a field across paragraphs": _paragraph(_mark("begin"), _code(" TOC "))
    + _paragraph(_mark("separate"))
    + _NUMBERED
    + _paragraph(_mark("end")),
    "a field in a content control and a link": _paragraph(
        "<w:sdt><w:sdtContent><w:hyperlink>",
        _mark("begin"),
        _PAGE,
        _mark("end"),
        "</w:hyperlink></w:sdtContent></w:sdt>",
    ),
    "a field in an equation": _paragraph(
        '<m:oMath xmlns:m="http://schemas.openxmlformats.org/'
        'officeDocument/2006/math"><m:e>',
        _mark("begin"),
        _PAGE,
        _mark("end"),
        "</m:e></m:oMath>",
    ),
}


@pytest.mark.parametrize("body", _ORDINARY.values(), ids=_ORDINARY.keys())
def test_accepts_fields_where_word_writes_them(body: str) -> None:
    """Checks text boxes and tracked edits of fields."""
    _accepts(documents.docx(body))


# Fields inserted around a wrapper that records no change of its own.
_WRAPPED_RESULTS = {
    "a content control": _paragraph(
        _tracked("ins", _mark("begin") + _PAGE + _mark("separate")),
        "<w:sdt><w:sdtPr/><w:sdtEndPr/><w:sdtContent>",
        _tracked("ins", _run("1")),
        "</w:sdtContent></w:sdt>",
        _tracked("ins", _mark("end")),
    ),
    "an equation": _paragraph(
        _tracked("ins", _mark("begin") + _PAGE + _mark("separate")),
        f"<m:oMath {_M}><m:f><m:fPr><m:ctrlPr>",
        _tracked("ins", "<w:rPr/>"),
        "</m:ctrlPr></m:fPr><m:num>",
        _tracked("ins", "<m:r><m:t>1</m:t></m:r>"),
        "</m:num><m:den>",
        _tracked("ins", "<m:r><m:t>2</m:t></m:r>"),
        "</m:den></m:f></m:oMath>",
        _tracked("ins", _mark("end")),
    ),
}


@pytest.mark.parametrize(
    "body", _WRAPPED_RESULTS.values(), ids=_WRAPPED_RESULTS.keys()
)
def test_refuses_an_inserted_field_with_a_wrapper_in_its_result(
    body: str,
) -> None:
    """Checks that only what records a change is part of it."""
    _refuses(documents.docx(body), "field")


def _by(author: int, content: str) -> str:
    return f'<w:ins w:id="1" w:author="{author}">{content}</w:ins>'


def test_accepts_many_tracked_changes_that_read_alike() -> None:
    """Checks that changes which leave one reading cost one."""
    switches = [_by(number, _code("\\\\h ")) for number in range(40)]

    _accepts(documents.docx(_field(_PAGE, *switches)))


def test_limits_the_readings_that_tracked_changes_leave() -> None:
    """Checks the bound on the ways a document can read at once."""
    halves = [
        _by(number, _mark("begin") + _PAGE + _mark("separate") * (number % 2))
        for number in range(10)
    ]

    _refuses(
        documents.docx(_paragraph(_mark("begin"), _PAGE, *halves)),
        "too many tracked changes",
    )


@pytest.mark.parametrize("depth", [20, 21])
def test_limits_how_deep_fields_nest(depth: int) -> None:
    """Checks the depth that Word allows."""
    inside = _mark("begin") + _code(" IF ")
    data = documents.docx(_paragraph(inside * depth + _mark("end") * depth))

    if depth > 20:
        _refuses(data, "field")
    else:
        _accepts(data)


def test_refuses_a_relative_address_that_starts_like_a_scheme() -> None:
    """Checks a quoted address that ends before any colon."""
    _refuses(documents.docx(_simple(' HYPERLINK "http" ')), "link")


def test_says_that_accepting_the_changes_can_help() -> None:
    """Checks the advice for a field."""
    data = documents.docx(_simple(" PRINT "))

    _refuses(data, "or accept or reject the tracked changes")


def test_refuses_an_online_video() -> None:
    """Checks a video that carries web page code."""
    video = (
        '<v:webVideoPr xmlns:v="http://schemas.microsoft.com/office/word/'
        '2012/wordprocessingDrawing" embeddedHtml="a"/>'
    )

    _refuses(documents.docx(parts={"word/a.xml": video}), "online video")
