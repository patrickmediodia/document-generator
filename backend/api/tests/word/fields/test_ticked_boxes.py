"""Tests which checkbox fields start ticked, as the template has them."""

from collections.abc import Sequence
import pathlib

import documents
import hypothesis
from hypothesis import strategies as st
import pytest
import stores

from app import api_models
from app.word import opening
from app.word.fields import field_list

_TICKED = ("1", "true", "on")
# A state without a value, which is then true.
_BARE = ("<w14:checked/>",)
_NOT_TICKED = ("0", "false", "off", "True", "yes", "")
# A ticked and an unticked box, as Word writes them.
_WORD_BOX = (
    '<w:p><w:sdt><w:sdtPr><w:alias w:val="Insured"/><w:tag w:val="insured"/>'
    '<w:id w:val="100233"/><w14:checkbox><w14:checked w14:val="{value}"/>'
    '<w14:checkedState w14:val="2612" w14:font="MS Gothic"/>'
    '<w14:uncheckedState w14:val="2610" w14:font="MS Gothic"/>'
    "</w14:checkbox></w:sdtPr><w:sdtContent><w:r><w:rPr><w:rFonts "
    'w:ascii="MS Gothic" w:eastAsia="MS Gothic" w:hAnsi="MS Gothic" '
    'w:hint="eastAsia"/></w:rPr><w:t>{symbol}</w:t></w:r></w:sdtContent>'
    "</w:sdt></w:p>"
)


def _box(state: str, name: str = "agreed", lock: str = "") -> str:
    """Builds a checkbox whose properties hold the given state.

    Returns:
        The control's XML.
    """
    return documents.control(
        f"<w14:checkbox>{state}</w14:checkbox>", tag=name, lock=lock
    )


def _checked(value: str) -> str:
    return f'<w14:checked w14:val="{value}"/>'


def _scan(body: str) -> field_list.Scan:
    return field_list.scan(opening.open_package(documents.docx(body)))


def _ticks(scan: field_list.Scan) -> dict[str, bool]:
    return {
        field.root.id: field.root.checked
        for field in scan.fields
        if isinstance(field.root, api_models.CheckboxField)
    }


def _differing(scan: field_list.Scan) -> list[str]:
    return [
        field.root.id
        for field in scan.fields
        if isinstance(field.root, api_models.CheckboxField)
        and field.root.differs
    ]


@pytest.mark.parametrize(
    ("value", "symbol"), [("1", "\u2612"), ("0", "\u2610")]
)
def test_reads_a_box_as_word_writes_it(value: str, symbol: str) -> None:
    """Checks the whole control that Word saves."""
    scan = _scan(_WORD_BOX.format(value=value, symbol=symbol))

    assert _ticks(scan) == {"name:insured": value == "1"}
    assert not scan.notices


@pytest.mark.parametrize(
    ("state", "ticked"),
    [(_checked(value), True) for value in _TICKED]
    + [(_checked(value), False) for value in _NOT_TICKED]
    + [(state, True) for state in _BARE]
    + [("", False)],
)
def test_reads_every_state(state: str, ticked: bool) -> None:
    """Checks each value, a missing one and a missing element."""
    assert _ticks(_scan(_box(state))) == {"name:agreed": ticked}


@pytest.mark.parametrize(
    ("state", "ticked"),
    [
        ('<w14:checked w:val="0"/>', False),
        ('<w14:checked w:val="1"/>', True),
        ('<w14:checked w:val="1" w14:val="0"/>', False),
        ('<w14:checked w:val="0" w14:val="1"/>', True),
    ],
)
def test_reads_a_box_as_libreoffice_writes_it(state: str, ticked: bool) -> None:
    """Checks a state in Word's main namespace, which w14's one overrides."""
    assert _ticks(_scan(_box(state))) == {"name:agreed": ticked}


def test_the_symbol_shown_does_not_tick_a_box() -> None:
    """Checks that only the control's state counts."""
    body = _WORD_BOX.format(value="0", symbol="\u2612")

    assert _ticks(_scan(body)) == {"name:insured": False}


def test_a_box_without_checkbox_settings_is_unticked() -> None:
    """Checks the shortest checkbox control."""
    body = documents.control(documents.CHECKBOX, tag="agreed")

    assert _ticks(_scan(body)) == {"name:agreed": False}


def test_names_boxes_that_differ_in_the_notices() -> None:
    """Checks one notice for each name, ahead of what was left out."""
    body = (
        _box(_checked("1"), "health_insurance")
        + _box(_checked("0"), "health_insurance")
        + _box(_checked("1"), "health_insurance")
        + documents.control("<w:picture/>", tag="photo")
    )

    scan = _scan(body)

    assert _ticks(scan) == {"name:health insurance": False}
    assert _differing(scan) == ["name:health insurance"]
    assert [notice.code for notice in scan.notices] == [
        api_models.NoticeCode.DIFFERING_CHECKBOXES,
        api_models.NoticeCode.UNSUPPORTED_CONTROL,
    ]
    assert "\u201cHealth insurance\u201d" in scan.notices[0].message


def test_names_boxes_that_differ_even_with_much_left_out() -> None:
    """Checks that a long list of other items does not push the name out."""
    body = (
        "".join(
            documents.control("<w:picture/>", tag=f"photo {number}")
            for number in range(field_list.MAX_NOTICES)
        )
        + _box(_checked("1"))
        + _box(_checked("0"))
    )

    notices = _scan(body).notices

    assert len(notices) == field_list.MAX_NOTICES
    assert notices[0].code is api_models.NoticeCode.DIFFERING_CHECKBOXES


@pytest.mark.parametrize(
    ("left_out", "differing"), [(1, field_list.MAX_NOTICES - 1), (40, 25)]
)
def test_leaves_room_for_what_was_left_out(
    left_out: int, differing: int
) -> None:
    """Checks that many differing names do not push every other notice out."""
    body = "".join(
        documents.control("<w:picture/>", tag=f"photo {number}")
        for number in range(left_out)
    ) + "".join(
        _box(_checked("1"), f"box {number}")
        + _box(_checked("0"), f"box {number}")
        for number in range(field_list.MAX_NOTICES + 10)
    )

    codes = [notice.code for notice in _scan(body).notices]

    assert len(codes) == field_list.MAX_NOTICES
    assert codes.count(api_models.NoticeCode.DIFFERING_CHECKBOXES) == differing


def test_a_locked_box_does_not_count() -> None:
    """Checks that only boxes that get filled are compared."""
    body = _box(_checked("0"), lock="sdtContentLocked") + _box(_checked("1"))

    scan = _scan(body)

    assert _ticks(scan) == {"name:agreed": True}
    assert [notice.code for notice in scan.notices] == [
        api_models.NoticeCode.LOCKED_CONTENT
    ]


_STATES = st.sampled_from(
    [_checked(value) for value in _TICKED + _NOT_TICKED] + [*_BARE, ""]
)


@hypothesis.settings(max_examples=200, derandomize=True, deadline=None)
@hypothesis.given(st.lists(_STATES, min_size=1, max_size=6), st.data())
def test_boxes_of_one_name_tick_only_together(
    states: Sequence[str], data: st.DataObject
) -> None:
    """Checks that any order of states gives the same answer."""
    ticking = [_checked(value) for value in _TICKED] + list(_BARE)
    ticked = [state in ticking for state in states]

    for order in (states, data.draw(st.permutations(states))):
        scan = _scan("".join(_box(state) for state in order))

        assert _ticks(scan) == {"name:agreed": all(ticked)}
        assert bool(_differing(scan)) == (len(set(ticked)) > 1)
        assert len(scan.notices) == (len(set(ticked)) > 1)


def _uploaded_ticks(template: object) -> list[object]:
    assert isinstance(template, dict)
    return [field.get("checked") for field in template["fields"]]


def test_upload_and_details_say_what_is_ticked(
    data_directory: pathlib.Path,
) -> None:
    """Checks both answers that describe a template."""
    content = documents.docx(
        _box(_checked("1"), "a") + _box(_checked("0"), "b")
    )
    with stores.client(data_directory) as client:
        uploaded = stores.upload(client, content).json()
        read = client.get("/api/templates/" + uploaded["id"]).json()

    assert _uploaded_ticks(uploaded) == [True, False]
    assert _uploaded_ticks(read) == [True, False]
