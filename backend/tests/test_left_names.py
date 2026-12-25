"""Tests what is said about names and fields that stay as they are."""

import documents
import filled
import pytest

from app import api_models
from app.word import check
from app.word import results

_Code = api_models.NoticeCode
_HYPERLINK = documents.OFFICE + "hyperlink"
_FIELD = documents.paragraph("{{client}}")
_WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE_NS = "http://schemas.openxmlformats.org/officeDocument/2006"
_DRAWING = (
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/'
    'wordprocessingDrawing" xmlns:v="urn:schemas-microsoft-com:vml"'
)
_LINKS = (
    "Names in link addresses were left as they are: {}. The link shows the "
    "answer but opens the old address. Correct the link in the finished "
    "document."
)
_COMMENTS = (
    "Names in comments were left as they are: {}. Comments are not filled. "
    "Change them in the finished document."
)
_PICTURES = (
    "Names in picture descriptions were left as they are: {}. Descriptions "
    "are not filled. Change them in the finished document."
)
_PROPERTIES = (
    "Names in document properties were left as they are: {}. Properties are "
    "not filled. Change them in the finished document."
)
_INSTRUCTIONS = (
    "Names in Word field instructions were left as they are: {}. "
    "Instructions are not filled. In Word, type the name as ordinary text "
    "instead, then upload the document again."
)
_FIELDS = (
    "Older form fields and mail merge fields cannot be filled and were left "
    "as they are: {}. In Word, type {{{{name}}}} in their place, or use "
    "content controls, then upload the document again."
)
_SETTINGLESS = (
    "Controls without settings cannot be filled and were left as they are: "
    "{}. In Word, type {{{{name}}}} in their place, or insert new content "
    "controls, then upload the document again."
)


def _quoted(*names: str) -> str:
    return ", ".join(f"\u201c{name}\u201d" for name in names)


def _scan(content: bytes) -> results.Accepted:
    scan = check.examine(content)
    assert isinstance(scan, results.Accepted), scan
    return scan


def _notices(content: bytes) -> list[tuple[api_models.NoticeCode, str]]:
    return [(n.code, n.message) for n in _scan(content).notices]


def _left(template: str, *names: str) -> list[tuple[_Code, str]]:
    return [(_Code.NAME_LEFT, template.format(_quoted(*names)))]


def _complex(*pieces: str, data: str = "", result: str = "shown") -> str:
    """Builds a field whose instruction is split over runs.

    Returns:
        The runs.
    """
    code = "".join(
        f'<w:r><w:instrText xml:space="preserve">{piece}</w:instrText></w:r>'
        for piece in pieces
    )
    return (
        f'<w:r><w:fldChar w:fldCharType="begin">{data}</w:fldChar></w:r>'
        f'{code}<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"<w:r><w:t>{result}</w:t></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )


def _simple(instruction: str) -> str:
    result = documents.paragraph_run("shown")
    return f'<w:fldSimple w:instr="{instruction}">{result}</w:fldSimple>'


def _in_paragraph(content: str) -> str:
    return f"<w:p>{content}</w:p>"


@pytest.mark.parametrize(
    "address",
    [
        "https://example.com/{{case_id}}",
        "https://example.com/%7B%7Bcase_id%7D%7D",
    ],
    ids=["typed", "encoded"],
)
def test_names_a_name_in_a_link_target(address: str) -> None:
    """Checks a relationship's address."""
    content = documents.docx(_FIELD, links=((_HYPERLINK, address, "External"),))

    assert _notices(content) == _left(_LINKS, "case_id")


@pytest.mark.parametrize(
    "field",
    [
        _simple(" HYPERLINK &quot;https://example.com/{{case_id}}&quot; "),
        _complex(' hyperlink "https://example.com/%7B%7Bcase', '_id%7D%7D" '),
    ],
    ids=["simple", "split"],
)
def test_names_a_name_in_a_hyperlink_instruction(field: str) -> None:
    """Checks a link that a field makes."""
    content = documents.docx(_FIELD + _in_paragraph(field))

    assert _notices(content) == _left(_LINKS, "case_id")


def _comments(body: str) -> bytes:
    xml = documents.part("comments", f'<w:comment w:id="1">{body}</w:comment>')
    return documents.docx(
        _FIELD,
        parts={"word/comments.xml": xml},
        links=(("comments", "comments.xml"),),
    )


def test_names_a_name_split_over_runs_in_a_comment() -> None:
    """Checks the comments part."""
    content = _comments(documents.paragraph("Ask {{rev", "iewer}} first"))

    assert _notices(content) == _left(_COMMENTS, "reviewer")


@pytest.mark.parametrize("attribute", ["descr", "title"])
def test_names_a_name_in_a_drawing(attribute: str) -> None:
    """Checks a drawing's description and title."""
    drawing = (
        f'<w:drawing><wp:inline><wp:docPr id="1" name="p" {attribute}="'
        '{{who}}"/></wp:inline></w:drawing>'
    )
    run = f"<w:r {_DRAWING}>{drawing}</w:r>"
    content = documents.docx(_FIELD + _in_paragraph(run))

    assert _notices(content) == _left(_PICTURES, "who")


@pytest.mark.parametrize("attribute", ["alt", "title"])
def test_names_a_name_in_an_older_picture(attribute: str) -> None:
    """Checks a VML shape's description and title."""
    shape = f'<w:pict><v:shape {attribute}="{{{{who}}}}"/></w:pict>'
    content = documents.docx(
        _FIELD + _in_paragraph(f"<w:r {_DRAWING}>{shape}</w:r>")
    )

    assert _notices(content) == _left(_PICTURES, "who")


def _properties() -> dict[str, str]:
    dc = 'xmlns:dc="http://purl.org/dc/elements/1.1/"'
    core = (
        f"<cp:coreProperties {dc} xmlns:cp="
        f'"{_PACKAGE}/metadata/core-properties">'
        "<dc:title>{{title_name}}</dc:title>"
        "<dc:subject>{{subject_name}}</dc:subject></cp:coreProperties>"
    )
    app = (
        f'<Properties xmlns="{_OFFICE_NS}/extended-properties">'
        "<Company>{{company_name}}</Company></Properties>"
    )
    custom = (
        f'<Properties xmlns="{_OFFICE_NS}/custom-properties" '
        f'xmlns:vt="{_OFFICE_NS}/docPropsVTypes"><property name="a">'
        "<vt:lpwstr>{{own_name}}</vt:lpwstr></property></Properties>"
    )
    return {
        "docProps/core.xml": core,
        "docProps/app.xml": app,
        "docProps/custom.xml": custom,
    }


def test_names_the_names_in_the_properties() -> None:
    """Checks every property that is read."""
    content = documents.docx(_FIELD, parts=_properties())

    assert _notices(content) == _left(
        _PROPERTIES, "title_name", "subject_name", "company_name", "own_name"
    )


def test_names_a_name_in_another_instruction() -> None:
    """Checks an instruction that makes no link."""
    field = _complex(' IF 1 = 1 "{{ye', 's}}" ')
    content = documents.docx(_FIELD + _in_paragraph(field))

    assert _notices(content) == _left(_INSTRUCTIONS, "yes")


def test_an_inner_field_keeps_its_instruction_apart() -> None:
    """Checks a field inside another's instruction."""
    inner = _complex(' MERGEFIELD "Reference" ')
    outer = _complex(' IF 1 = 1 "{{a}}" ').replace(
        "</w:instrText></w:r>", f"</w:instrText></w:r>{inner}"
    )
    content = documents.docx(_FIELD + _in_paragraph(outer))

    assert _notices(content) == [
        *_left(_INSTRUCTIONS, "a"),
        (_Code.UNSUPPORTED_CONTROL, _FIELDS.format(_quoted("Reference"))),
    ]


@pytest.mark.parametrize(
    "field",
    [
        _simple(" MERGEFIELD Surname \\* MERGEFORMAT "),
        _complex(' MERGEFIELD "Surna', 'me" '),
        _complex(
            " FORMTEXT ",
            data='<w:ffData><w:name w:val="Surname"/></w:ffData>',
        ),
    ],
    ids=["simple merge", "split merge", "older form field"],
)
def test_reports_a_field_that_cannot_be_filled(field: str) -> None:
    """Checks merge fields and older form fields."""
    content = documents.docx(_FIELD + _in_paragraph(field))

    assert _notices(content) == [
        (_Code.UNSUPPORTED_CONTROL, _FIELDS.format(_quoted("Surname")))
    ]


def test_one_line_stands_for_80_merge_fields() -> None:
    """Checks that names of one kind are grouped."""
    fields = "".join(
        _in_paragraph(_simple(f" MERGEFIELD Column{number} "))
        for number in range(80)
    )
    content = documents.docx(_FIELD + fields)

    quoted = _quoted(*(f"Column{number}" for number in range(5)))
    assert _notices(content) == [
        (_Code.UNSUPPORTED_CONTROL, _FIELDS.format(f"{quoted} and 75 more"))
    ]


def test_counts_only_so_many_names() -> None:
    """Checks the limit on the count."""
    fields = "".join(
        _simple(f" MERGEFIELD Column{number} ") for number in range(1_100)
    )
    content = documents.docx(_FIELD + _in_paragraph(fields))

    assert "and over 995 more." in _notices(content)[0][1]


@pytest.mark.parametrize(
    "inside",
    [
        documents.paragraph_run("Old words"),
        documents.paragraph("Old") + documents.paragraph("words"),
    ],
    ids=["one run", "two paragraphs"],
)
def test_reports_a_control_without_settings(inside: str) -> None:
    """Checks that its words are quoted."""
    control = f"<w:sdt><w:sdtContent>{inside}</w:sdtContent></w:sdt>"
    content = documents.docx(_FIELD + control)

    assert _notices(content) == [
        (_Code.UNSUPPORTED_CONTROL, _SETTINGLESS.format(_quoted("Old words")))
    ]


def test_names_in_a_control_without_settings_stay_fields() -> None:
    """Checks that nothing is reported when its names are fields."""
    inside = documents.paragraph("{{client}}")
    content = documents.docx(
        f"<w:sdt><w:sdtContent>{inside}</w:sdtContent></w:sdt>"
    )

    assert _notices(content) == []


def test_removed_content_is_not_reported() -> None:
    """Checks a field that tracked changes removed."""
    removed = (
        '<w:del w:id="1" w:author="a"><w:r><w:fldChar w:fldCharType="begin"/>'
        "</w:r><w:r><w:delInstrText> MERGEFIELD a </w:delInstrText></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:del>'
    )
    content = documents.docx(_FIELD + _in_paragraph(removed))

    assert _notices(content) == []


def test_links_come_first_after_what_to_check() -> None:
    """Checks the order of the notices."""
    locked = documents.control(
        content=documents.paragraph_run("{{a}}"), lock="contentLocked"
    )
    boxes = documents.control(documents.CHECKBOX, tag="box") + (
        documents.control(
            '<w14:checkbox><w14:checked w14:val="1"/></w14:checkbox>',
            tag="box",
        )
    )
    content = documents.docx(
        _FIELD + _in_paragraph(locked + boxes + _simple(" MERGEFIELD b ")),
        links=((_HYPERLINK, "https://example.com/{{c}}", "External"),),
    )

    assert [code for code, _ in _notices(content)] == [
        _Code.DIFFERING_CHECKBOXES,
        _Code.NAME_LEFT,
        _Code.UNSUPPORTED_CONTROL,
        _Code.LOCKED_CONTENT,
    ]


def test_the_visible_text_is_still_filled() -> None:
    """Checks that a link's notice does not stop filling."""
    content = documents.docx(
        _FIELD, links=((_HYPERLINK, "mailto:{{client}}", "External"),)
    )

    made = filled.fill(content, {"name:client": "Ada"})

    assert filled.paragraphs(filled.part(made)) == ["Ada"]


def test_says_where_the_names_are_when_nothing_can_be_filled() -> None:
    """Checks the refusal of a document without fields."""
    content = documents.docx(
        _in_paragraph(_simple(" MERGEFIELD b ")),
        links=((_HYPERLINK, "https://example.com/{{c}}", "External"),),
    )

    refused = check.examine(content)

    assert isinstance(refused, results.Refused)
    assert refused.code == api_models.ErrorCode.NO_FIELDS
    assert refused.message.endswith(
        " These were left out: names in link addresses, older form fields and "
        "mail merge fields."
    )
