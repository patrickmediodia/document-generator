"""Tests starts where a text box is saved in two forms."""

import documents
import filled
import pytest
import start_documents as built


def _box(first: str, second: str) -> bytes:
    return documents.docx(
        "<mc:AlternateContent>"
        f'<mc:Choice Requires="wps">{first}</mc:Choice>'
        f"<mc:Fallback>{second}</mc:Fallback>"
        "</mc:AlternateContent>"
    )


_NEW = built.text(built.run("New Name"))
_OLD = built.text(built.run("Old Name"))


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (_NEW, _OLD),
        (_NEW, built.text(built.run("Ask"), mark=built.SHOWING)),
        (
            built.date("15 September 2026", "2026-09-15"),
            built.date("16 September 2026", "2026-09-16"),
        ),
        (
            built.date("15 September 2026", "2026-09-15"),
            built.date("16/09/2026", "2026-09-16", "dd/MM/yyyy"),
        ),
    ],
)
def test_forms_that_differ_start_empty_and_both_are_filled(
    first: str, second: str
) -> None:
    """Checks that neither form keeps a text that the other does not have."""
    source = _box(first, second)
    found = built.scan(source)

    data = filled.fill(source, built.answers(found))

    assert built.starts(found) == {"name:a": ""}
    assert ["do not all say the same" in n for n in built.notices(found)] == [
        True
    ]
    assert not any(filled.paragraphs(filled.part(data)))


def test_forms_that_say_the_same_are_kept() -> None:
    """Checks the usual text box."""
    source = _box(_NEW, _NEW)
    found = built.scan(source)

    data = filled.fill(source, built.answers(found))

    assert built.starts(found) == {"name:a": "New Name"}
    assert filled.entries(data) == filled.entries(source)
