"""Tests that a filled copy of an accepted template can be uploaded again."""

import documents
import filled
import pytest

from app import api_models
from app.word import check
from app.word import results

_PROMPT = "Choose"
_ITEMS = ((_PROMPT, "none"), ("One", "1"))


def _box(tag: str, text: str) -> str:
    return documents.control(content=documents.paragraph(text), tag=tag)


def _wrapped_box(tag: str, text: str) -> str:
    """Builds a box around text in a wrapper that Google Docs writes.

    Returns:
        The box's XML.
    """
    wrapper = documents.control(
        content=documents.paragraph(text), tag="goog_rdk_0"
    )
    return documents.control(content=wrapper, tag=tag)


def _refusal(content: bytes) -> api_models.ErrorCode | None:
    result = check.examine(content)
    return result.code if isinstance(result, results.Refused) else None


def _ids(content: bytes) -> list[str]:
    result = check.examine(content)
    assert isinstance(result, results.Accepted), result
    return [field.root.id for field in result.fields]


@pytest.mark.parametrize(
    "kind",
    [
        documents.CHECKBOX,
        documents.DATE,
        documents.choices("dropDownList", ("One", "1")),
    ],
)
@pytest.mark.parametrize(
    "box",
    [
        _box("tick", "{{who}}"),
        "<w:p>"
        + documents.control(
            content=documents.paragraph_run("{{who}}"), tag="tick"
        )
        + "</w:p>",
        _wrapped_box("tick", "{{who}}"),
    ],
)
def test_a_box_that_would_become_a_conflicting_field_is_refused(
    kind: str, box: str
) -> None:
    """Checks a rich text box that is a field once its marker is gone."""
    other = documents.control(kind, tag="tick")
    template = documents.docx(f"<w:p>{other}</w:p>{box}")

    assert _refusal(template) == api_models.ErrorCode.FIELD_CONFLICT


_NOTE = documents.control(documents.TEXT, tag="note")
_TICK = documents.control(documents.CHECKBOX, tag="tick")


@pytest.mark.parametrize(
    "body",
    [
        _box("note", "{{who}}"),
        _box("who", "{{who}}"),
        _wrapped_box("note", "{{who}}"),
        f"<w:p>{_NOTE}</w:p>" + _box("note", "{{who}}"),
        # A group fixes its text, so the box keeps its marker.
        f"<w:p>{_TICK}</w:p>"
        + documents.control("<w:group/>", _box("tick", "{{who}}"), tag="group")
        + documents.paragraph("{{who}}"),
    ],
)
def test_a_box_that_can_become_a_field_is_accepted(body: str) -> None:
    """Checks that the filled copy of such a template is accepted too."""
    template = documents.docx(body)

    again = check.examine(filled.fill(template, {}))

    assert isinstance(again, results.Accepted), again


def test_boxes_that_would_become_too_many_fields_are_refused() -> None:
    """Checks the limit against the fields of the filled copy."""
    body = "".join(_box(f"box {number}", "{{a}}") for number in range(501))

    assert (
        _refusal(documents.docx(body))
        == api_models.ErrorCode.CONTENTS_TOO_LARGE
    )


def test_markers_that_are_written_over_leave_room_for_boxes() -> None:
    """Checks that a marker and its box do not both count."""
    body = "".join(
        _box(f"box {number}", f"{{{{marker {number}}}}}")
        for number in range(300)
    )

    again = filled.fill(documents.docx(body), {})

    assert len(_ids(again)) == 300


def test_a_prompt_in_a_list_does_not_make_two_lists_differ() -> None:
    """Checks a filled copy whose boxes no longer show a prompt."""
    prompted = documents.control(
        documents.choices("dropDownList", *_ITEMS) + "<w:showingPlcHdr/>",
        documents.paragraph_run(_PROMPT),
        tag="list",
    )
    plain = documents.control(
        documents.choices("dropDownList", *_ITEMS[1:]), tag="list"
    )
    template = documents.docx(f"<w:p>{prompted}{plain}</w:p>")

    again = filled.fill(template, {"name:list": "One"})

    assert _ids(again) == ["name:list"]


def _mark(kind: str) -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


_CODE = "<w:r><w:instrText> PAGE </w:instrText></w:r>"
_SHOWN = documents.paragraph_run("1")


@pytest.mark.parametrize(
    ("before", "held", "after"),
    [
        (_mark("begin") + _CODE + _mark("separate"), _mark("end"), ""),
        ("", _mark("begin") + _CODE, _mark("separate") + _mark("end")),
    ],
    ids=["end", "beginning"],
)
def test_a_box_that_holds_part_of_a_field_is_not_filled(
    before: str, held: str, after: str
) -> None:
    """Checks that filling never takes a field apart."""
    box = documents.control(documents.CHECKBOX, held, tag="tick")
    template = documents.docx(
        f"<w:p>{before}{box}{after}</w:p>" + documents.paragraph("{{who}}")
    )

    assert _ids(template) == ["name:who"]
    # The only other field is a marker, which is written over.
    assert _refusal(filled.fill(template, {})) == api_models.ErrorCode.NO_FIELDS


def test_a_box_that_holds_a_whole_field_is_filled() -> None:
    """Checks that only a field that reaches outside a box matters."""
    field = _mark("begin") + _CODE + _mark("separate") + _SHOWN + _mark("end")
    box = documents.control(documents.TEXT, field, tag="page")

    assert _ids(documents.docx(f"<w:p>{box}</w:p>")) == ["name:page"]
