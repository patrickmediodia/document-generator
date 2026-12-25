"""Tests what the app tells the second run, from a scan and the answers."""

import documents
import pytest

from app import api_models
from app import errors
from app.word import check
from app.word import results
from app.word.filling import prepare

DATES = documents.control(documents.DATE, tag="day")


def _scan(body: str) -> results.Accepted:
    result = check.examine(documents.docx(f"<w:p>{body}</w:p>"))
    assert isinstance(result, results.Accepted), result
    return result


def test_writes_each_date_as_its_style_says() -> None:
    """Checks the written dates and the values."""
    body = DATES + documents.paragraph_run("{{name}}")

    made = prepare.make(
        _scan(body), {"name:day": "2026-04-04", "name:name": "a"}
    )

    assert made.values == {"name:day": "2026-04-04", "name:name": "a"}
    assert [(date.field, date.text) for date in made.dates] == [
        ("name:day", "4 April 2026")
    ]


def test_writes_nothing_for_a_blank_date() -> None:
    """Checks a missing answer."""
    made = prepare.make(_scan(DATES), {})

    assert made.values == {"name:day": ""}
    assert [date.text for date in made.dates] == [""]


@pytest.mark.parametrize(
    ("places", "refused"), [(416_666, False), (416_667, True)]
)
def test_counts_written_dates_towards_the_text_that_is_added(
    places: int, refused: bool
) -> None:
    """Checks dates of 12 characters against five million."""
    scan = _scan(DATES)
    scan.dates[0] = scan.dates[0].model_copy(update={"place_count": places})
    answers: dict[str, str | bool] = {"name:day": "2026-04-04"}

    if not refused:
        assert prepare.make(scan, answers)
        return
    with pytest.raises(errors.RefusedError) as refusal:
        prepare.make(scan, answers)

    assert refusal.value.code == api_models.ErrorCode.ANSWERS_TOO_LARGE


def test_counts_both_forms_of_a_text_box() -> None:
    """Checks that the places of a scan are what text is multiplied by."""
    scan = _scan(documents.paragraph_run("{{a}}"))
    scan.place_counts["name:a"] = 501

    with pytest.raises(errors.RefusedError):
        prepare.make(scan, {"name:a": "x" * 10_000})
