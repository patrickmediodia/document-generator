"""Tests what is said about names and fields that stay as they are."""

import time
import tracemalloc

import documents
import filled
from lxml import etree
import pytest

from app import api_models
from app.word import check
from app.word import results
from app.word.fields import left_reading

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


def _left_alone(content: bytes) -> list[tuple[api_models.NoticeCode, str]]:
    """Reads the notices about what stays, not about how a field starts.

    Returns:
        The code and message of each.
    """
    return [
        (code, message)
        for code, message in _notices(content)
        if code is not _Code.STARTS_EMPTY
    ]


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


def _link(address: str) -> tuple[str, str, str]:
    return (_HYPERLINK, address, "External")


def _linked(text: str) -> str:
    relationships = f'xmlns:r="{documents.OFFICE.rstrip("/")}"'
    run = documents.paragraph_run(text)
    return f'<w:hyperlink {relationships} r:id="r0">{run}</w:hyperlink>'


_REPLACED = {
    "merge field": _simple(" MERGEFIELD Surname "),
    "older form field": _complex(
        " FORMTEXT ", data='<w:ffData><w:name w:val="Surname"/></w:ffData>'
    ),
    "link field": _complex(' HYPERLINK "https://example.com/{{case_id}}" '),
    "picture": (
        f"<w:r {_DRAWING}><w:drawing><wp:inline>"
        '<wp:docPr id="1" name="p" descr="{{who}}"/></wp:inline></w:drawing>'
        "</w:r>"
    ),
}


@pytest.mark.parametrize(
    ("kind", "inside"),
    [
        (kind, inside)
        for kind in (documents.TEXT, "")
        for name, inside in _REPLACED.items()
        # A rich text control with a picture cannot be filled.
        if kind or name != "picture"
    ],
)
def test_nothing_in_a_filled_control_is_reported(
    kind: str, inside: str
) -> None:
    """Checks that what filling replaces is not said to stay."""
    control = documents.control(kind, inside, tag="notes")
    content = documents.docx(_in_paragraph(control))

    assert _left_alone(content) == []
    made = filled.entries(filled.fill(content, {"name:notes": "Ada"}))
    document = made["word/document.xml"]
    assert not any(
        mark in document for mark in (b"Surname", b"{{case_id", b"{{who")
    )


def test_a_link_that_a_filled_control_replaces_is_not_reported() -> None:
    """Checks a control that starts empty around a link."""
    inside = _linked("here") + "<w:r><w:sym/></w:r>"
    control = documents.control(documents.TEXT, inside, tag="notes")
    content = documents.docx(
        _in_paragraph(control),
        links=(_link("https://example.com/{{case_id}}"),),
    )

    assert _left_alone(content) == []


def test_says_when_a_link_stays_with_the_text_of_its_field() -> None:
    """Checks a control that starts with text around a link."""
    control = documents.control(documents.TEXT, _linked("here"), tag="notes")
    content = documents.docx(
        _in_paragraph(control),
        links=(_link("https://example.com/{{case_id}}"),),
    )

    message = (
        "Links inside fields have names in their addresses: \u201ccase_id"
        "\u201d. If you leave a field's text unchanged, its link stays, name "
        "and all. If you change the text, the link is removed. To correct a "
        "link, change it in Word, then upload the document again."
    )
    assert _notices(content) == [(_Code.NAME_LEFT, message)]
    kept = filled.part(filled.fill(content, {"name:notes": "here"}))
    changed = filled.part(filled.fill(content, {"name:notes": "there"}))
    assert filled.find(kept, ".//w:hyperlink")
    assert not filled.find(changed, ".//w:hyperlink")


def test_a_link_outside_every_control_is_reported() -> None:
    """Checks a link that is used both in a filled control and outside."""
    control = documents.control(documents.TEXT, _linked(""), tag="notes")
    content = documents.docx(
        _in_paragraph(control + _linked("here")),
        links=(_link("https://example.com/{{case_id}}"),),
    )

    assert _notices(content) == _left(_LINKS, "case_id")


@pytest.mark.parametrize(
    ("instruction", "name"),
    [
        (" ADDRESSBLOCK \\f &quot;x&quot; ", "AddressBlock"),
        (" GREETINGLINE \\e &quot;Dear Sir&quot; ", "GreetingLine"),
        (" MERGEFIELD&#9;Surname ", "Surname"),
        (" MERGEFIELD&#10;Surname ", "Surname"),
        (" MERGEFIELD&quot;Surname&quot; ", "Surname"),
    ],
    ids=["address", "greeting", "tab", "line break", "quote"],
)
def test_reads_every_merge_field(instruction: str, name: str) -> None:
    """Checks the codes of mail merge and what can end them."""
    content = documents.docx(_FIELD + _in_paragraph(_simple(instruction)))

    assert _notices(content) == [
        (_Code.UNSUPPORTED_CONTROL, _FIELDS.format(_quoted(name)))
    ]


@pytest.mark.parametrize(
    "instruction",
    [
        " HYPERLINK&#9;&quot;https://example.com/{{a}}&quot; ",
        " HYPERLINK&quot;https://example.com/%7B%7Ba%7D%7D&quot; ",
    ],
    ids=["tab", "quote"],
)
def test_reads_a_link_whose_code_ends_without_a_space(
    instruction: str,
) -> None:
    """Checks what can end the code of a link."""
    content = documents.docx(_FIELD + _in_paragraph(_simple(instruction)))

    assert _notices(content) == _left(_LINKS, "a")


@pytest.mark.parametrize(
    "tooltip",
    ["\\o &quot;{{tip}}&quot;", "\\O&quot;say \\&quot;{{tip}}\\&quot;&quot;"],
    ids=["spaced", "attached"],
)
def test_a_tooltip_is_no_link_address(tooltip: str) -> None:
    """Checks what a link shows when the pointer rests on it."""
    instruction = f" HYPERLINK &quot;https://example.com/&quot; {tooltip} "
    content = documents.docx(_FIELD + _in_paragraph(_simple(instruction)))

    assert _notices(content) == []


def test_a_name_in_a_comment_can_hold_a_non_breaking_hyphen() -> None:
    """Checks that a comment's text is read as the body's is."""
    content = _comments(
        "<w:p><w:r><w:t>{{case</w:t><w:noBreakHyphen/><w:t>id}}</w:t>"
        "</w:r></w:p>"
    )

    assert _notices(content) == _left(_COMMENTS, "case-id")


def _nested(depth: int, element: str, text: str) -> str:
    return f"<{element}>" * depth + text + f"</{element}>" * depth


@pytest.mark.parametrize("depth", [1, 240])
def test_reads_nested_properties_once(depth: int) -> None:
    """Checks that the time does not grow with the nesting."""
    names = "{{a}} " * 45_000
    vt = f'xmlns:vt="{_OFFICE_NS}/docPropsVTypes"'
    vector = _nested(depth, "vt:vector", names)
    custom = (
        f'<Properties xmlns="{_OFFICE_NS}/custom-properties" {vt}>'
        f"<property>{vector}</property>"
        "</Properties>"
    )
    dc = 'xmlns:dc="http://purl.org/dc/elements/1.1/"'
    title = _nested(depth, "dc:title", names)
    core = (
        f"<cp:coreProperties {dc} xmlns:cp="
        f'"{_PACKAGE}/metadata/core-properties">'
        f"{title}</cp:coreProperties>"
    )
    content = documents.docx(
        _FIELD,
        parts={"docProps/custom.xml": custom, "docProps/core.xml": core},
    )
    start = time.perf_counter()

    notices = _notices(content)

    assert time.perf_counter() - start < 5
    assert notices == _left(_PROPERTIES, "a")


def test_keeps_little_of_link_targets_full_of_names() -> None:
    """Checks that the memory does not grow with the names in targets."""
    address = "https://example.com/" + "".join(
        f"{{{{n{number}}}}}" for number in range(100_000)
    )
    root = etree.fromstring(documents.relationships(_link(address)))
    reading = left_reading.Reading()
    tracemalloc.start()

    reading.read("word/_rels/document.xml.rels", root, has_fields=False)

    kept, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert kept < 1_000_000


def test_a_link_that_stays_is_named_past_the_limit_on_links() -> None:
    """Checks that no link is passed over once no more are kept apart."""
    addresses = [f"https://example.com/{{{{a}}}}?{n}" for n in range(1_001)]
    links = tuple(map(_link, [*addresses, "https://example.com/{{last}}"]))
    content = documents.docx(_FIELD, links=links)

    assert _notices(content) == _left(_LINKS, "a", "last")


def test_one_relationship_keeps_each_name_once() -> None:
    """Checks a target that repeats a name."""
    address = "https://example.com/" + "{{a}}" * 5_000 + "{{b}}"
    content = documents.docx(_FIELD, links=(_link(address),))

    assert _notices(content) == _left(_LINKS, "a", "b")
