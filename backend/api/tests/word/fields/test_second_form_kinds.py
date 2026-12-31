"""Tests fields whose second saved form holds another kind of control."""

import pathlib

import documents
import filled
import pytest
import start_documents as built
import stores

_DATE = built.date("15 September 2026", "2026-09-15")
_FIRST_FORMS = {
    "text": (built.text(built.run("Acme")), "Acme"),
    "marker": (documents.paragraph("{{a}}"), "{{a}}"),
    "dropdown": (built.choice("Green"), "Green"),
}


def _box(first: str, second: str) -> bytes:
    return documents.docx(
        "<mc:AlternateContent>"
        f'<mc:Choice Requires="wps">{first}</mc:Choice>'
        f"<mc:Fallback>{second}</mc:Fallback>"
        "</mc:AlternateContent>"
    )


@pytest.mark.parametrize("first", _FIRST_FORMS)
def test_a_date_in_a_second_form_gives_no_other_field_a_start(
    first: str, tmp_path: pathlib.Path
) -> None:
    """Checks the upload, and that the untouched form can be sent."""
    control, shown = _FIRST_FORMS[first]
    with stores.client(tmp_path) as client:
        template = stores.upload(client, _box(control, _DATE)).json()
        starts = {field["id"]: field["start"] for field in template["fields"]}
        identifier = template["id"]
        made = client.post(
            f"/api/templates/{identifier}/documents",
            json={"format": "word", "answers": starts},
        )

    assert starts == {"name:a": ""}
    assert ["do not all" in n["message"] for n in template["notices"]] == [True]
    assert made.status_code == 200, made.text
    assert shown not in filled.paragraphs(filled.part(made.content))[0]


@pytest.mark.parametrize(
    "second",
    [built.text(built.run("15 September 2026")), documents.paragraph("{{a}}")],
)
def test_another_kind_in_a_second_form_empties_a_date(second: str) -> None:
    """Checks a date field whose copy is no date."""
    found = built.scan(_box(_DATE, second))

    assert built.starts(found) == {"name:a": ""}
    assert ["do not all say" in n for n in built.notices(found)] == [True]


@pytest.mark.parametrize("second", [_DATE, built.text(built.run("Acme"))])
def test_a_checkbox_starts_empty_of_nothing(second: str) -> None:
    """Checks that a checkbox gets no notice about a start."""
    box = documents.control(documents.CHECKBOX, tag="a")

    found = built.scan(_box(f"<w:p>{box}</w:p>", second))

    assert not built.notices(found)
