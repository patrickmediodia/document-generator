"""Tests which `{{name}}` text in Word equations is reported as left there."""

from collections.abc import Sequence
import time

import documents
import filled
from lxml import etree
import pytest

from app import api_models
from app import errors
from app.word import markup
from app.word import opening
from app.word.fields import field_list
from app.word.places import equation_text

_MATH = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
_MESSAGE = (
    "A name inside an equation was left as it is: \u201c{}\u201d. Equations "
    "can't be filled. In Word, type it outside the equation, then upload the "
    "document again."
)
_FIELD = documents.paragraph("{{client}}")
_RATE = "<m:r><m:t>{{rate}}</m:t></m:r>"
_OPENING = "<m:r><m:t>{{a</m:t></m:r>"
_CLOSING = "<m:r><m:t>}}</m:t></m:r>"


def _equation(*content: str) -> str:
    inside = "".join(content)
    return f"<w:p><m:oMath {_MATH}>{inside}</m:oMath></w:p>"


def _text(*pieces: str) -> str:
    return "".join(f"<m:r><m:t>{piece}</m:t></m:r>" for piece in pieces)


def _brackets(begin: str, end: str, *arguments: str) -> str:
    properties = f'<m:begChr m:val="{begin}"/><m:endChr m:val="{end}"/>'
    inside = "".join(f"<m:e>{argument}</m:e>" for argument in arguments)
    return f"<m:d><m:dPr>{properties}</m:dPr>{inside}</m:d>"


def _braces(*arguments: str) -> str:
    return _brackets("{", "}", *arguments)


def _scan(body: str) -> field_list.Scan:
    return field_list.scan(opening.open_package(documents.docx(body)))


def _notices(body: str) -> list[tuple[api_models.NoticeCode, str]]:
    return [(n.code, n.message) for n in _scan(body + _FIELD).notices]


def _left(*names: str) -> list[tuple[api_models.NoticeCode, str]]:
    code = api_models.NoticeCode.MARKER_IN_EQUATION
    return [(code, _MESSAGE.format(name)) for name in names]


_ONE_NAME = {
    "in one piece": _equation(_text("x={{rate}}")),
    "split over pieces": _equation(_text("{", "{ra", "te}", "}")),
    "in a fraction": _equation(f"<m:f><m:num>{_RATE}</m:num><m:den/></m:f>"),
    "in a root": _equation(f"<m:rad><m:deg/><m:e>{_RATE}</m:e></m:rad>"),
    "in an inserted run": _equation(
        f'<w:ins w:id="1" w:author="a">{_text("{{rate}}")}</w:ins>'
    ),
    "with braces as bracket objects": _equation(
        _braces(_braces(_text("rate")))
    ),
    "with one brace typed and one as an object": _equation(
        _text("{"), _braces(_text("rate")), _text("}")
    ),
    "with typed braces inside parentheses": _equation(
        _brackets("(", ")", _text("{{rate}}"))
    ),
    "twice": _equation(_text("{{rate}}+{{ rate }}")) * 2,
    "in an equation paragraph": (
        f"<w:p><m:oMathPara {_MATH}><m:oMath>{_RATE}</m:oMath>"
        "</m:oMathPara></w:p>"
    ),
    "in an equation inside an equation": _equation(
        f"<m:oMath>{_RATE}</m:oMath>"
    ),
}


@pytest.mark.parametrize("body", _ONE_NAME.values(), ids=_ONE_NAME)
def test_reports_a_name_in_an_equation_once(body: str) -> None:
    """Checks each way that an equation can hold a name."""
    assert _notices(body) == _left("rate")


def test_reports_each_name_in_an_equation() -> None:
    """Checks two names, in the order they stand."""
    body = _equation(_text("{{rate}}\u00d7{{term}}"))

    assert _notices(body) == _left("rate", "term")


def test_reports_a_name_in_a_text_box_once() -> None:
    """Checks a text box, which Word saves in two forms."""
    inside = f"<w:txbxContent>{_equation(_RATE)}</w:txbxContent>"
    compatibility = (
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
    )
    body = (
        f'<w:p><w:r><mc:AlternateContent {compatibility} xmlns:x="urn:x">'
        f'<mc:Choice Requires="x"><w:drawing>{inside}</w:drawing></mc:Choice>'
        f"<mc:Fallback><w:pict>{inside}</w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )

    assert _notices(body) == _left("rate")


_NO_NAME = {
    "a set of sets": _equation(_text("{{1,2},{3}}")),
    "a set of sets as bracket objects": _equation(
        _braces(_braces(_text("1,2")), _braces(_text("3")))
    ),
    "a set": _equation(_braces(_text("x"))),
    "two arguments of one bracket": _equation(
        _braces(_braces(_text("a"), _text("b")) + _text("c}"))
    ),
    "braces parted by a fraction": _equation(
        _text("{{a"), "<m:f><m:num/><m:den/></m:f>", _text("}}")
    ),
    "braces in two parts of a fraction": _equation(
        f"<m:f><m:num>{_OPENING}</m:num><m:den>{_CLOSING}</m:den></m:f>"
    ),
    "braces in two equations": _equation(_text("{{a")) + _equation(_text("}}")),
    "no name between the braces": _equation(_text("{{ }}")),
    "deleted text": _equation(
        f'<w:del w:id="1" w:author="a">{_text("{{rate}}")}</w:del>'
    ),
    "text moved away": _equation(
        f'<w:moveFrom w:id="1" w:author="a">{_text("{{rate}}")}</w:moveFrom>'
    ),
    "a deleted equation": (
        '<w:p><w:del w:id="1" w:author="a">'
        f"<m:oMath {_MATH}>{_RATE}</m:oMath></w:del></w:p>"
    ),
}


@pytest.mark.parametrize("body", _NO_NAME.values(), ids=_NO_NAME)
def test_reports_nothing_for_mathematics_or_deleted_names(body: str) -> None:
    """Checks equations that hold no name."""
    assert _notices(body) == []


def test_fills_the_same_name_outside_the_equation() -> None:
    """Checks that the field is listed, with only its place outside."""
    scan = _scan(documents.paragraph("{{rate}}") + _equation(_text("{{rate}}")))

    assert [(f.root.id, f.root.occurrences) for f in scan.fields] == [
        ("name:rate", 1)
    ]
    assert [(n.code, n.message) for n in scan.notices] == _left("rate")


def test_refuses_a_document_with_names_only_in_equations() -> None:
    """Checks that the refusal says they were left out."""
    with pytest.raises(errors.RefusedError) as caught:
        _scan(_equation(_text("{{rate}}")))

    assert caught.value.code == api_models.ErrorCode.NO_FIELDS
    assert caught.value.message.endswith(
        " These were left out: names inside equations."
    )


@pytest.mark.parametrize(
    "separators", ["|", "x" * 100_000], ids=["ordinary", "very long"]
)
def test_takes_one_character_of_a_bracket_setting(
    separators: Sequence[str],
) -> None:
    """Checks that a long setting is not repeated for each argument."""
    arguments = "<m:e/>" * 10_000
    bracket = (
        f'<m:d><m:dPr><m:sepChr m:val="{separators}"/></m:dPr>{arguments}</m:d>'
    )

    assert _notices(_equation(bracket, _text("{{rate}}"))) == _left("rate")


def _seconds_to_read(fallbacks: int, choice: str) -> float:
    compatibility = (
        "http://schemas.openxmlformats.org/markup-compatibility/2006"
    )
    many = "<mc:Fallback/>" * fallbacks
    equation = etree.fromstring(
        f'<m:oMath {_MATH} xmlns:mc="{compatibility}">{choice}{many}</m:oMath>'
    )
    times = []
    for _ in range(3):
        start = time.process_time()
        list(equation_text.find(equation))
        times.append(time.process_time() - start)
    return min(times)


@pytest.mark.parametrize("choice", ["", "<mc:Choice/>"], ids=["none", "one"])
def test_reads_many_fallbacks_in_time_with_their_number(choice: str) -> None:
    """Checks that the siblings are not searched again for each fallback."""
    few = _seconds_to_read(4_000, choice)

    # Eight times as many take about 8 times as long, and 64 if squared.
    assert _seconds_to_read(32_000, choice) < 24 * few


def test_leaves_the_equation_unchanged_when_filling() -> None:
    """Checks that only the field outside is written."""
    equation = _equation(_text("{{rate}}"))
    content = documents.docx(documents.paragraph("{{rate}}") + equation)

    part = filled.part(filled.fill(content, {"name:rate": "5"}))

    assert [text.text for text in filled.find(part, ".//w:t")] == ["5"]
    assert [text.text for text in part.iter(f"{markup.MATH}t")] == ["{{rate}}"]
