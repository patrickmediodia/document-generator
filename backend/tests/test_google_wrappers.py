"""Tests that the wrappers Google Docs writes are not read as controls."""

import documents
import filled
import pytest

from app import api_models
from app.word import check
from app.word import results

Notice = api_models.NoticeCode


def _wrapper(content: str, number: int = 0, lock: str = "") -> str:
    """Wraps content as a Google Docs export does.

    Returns:
        The wrapper's XML.
    """
    return documents.control(
        content=content, tag=f"goog_rdk_{number}", lock=lock
    )


def _scan(body: str) -> results.Accepted:
    scan = check.examine(documents.docx(body))
    assert isinstance(scan, results.Accepted), scan
    return scan


def _identifiers(body: str) -> list[str]:
    return [field.root.id for field in _scan(body).fields]


def _notices(body: str) -> list[tuple[Notice, str]]:
    """Reads each notice and what it quotes.

    Returns:
        The code and the quoted words.
    """
    return [
        (notice.code, notice.message.split("\u201c")[1].split("\u201d")[0])
        for notice in _scan(body).notices
    ]


def _left_blank(body: str) -> list[str]:
    content = filled.fill(documents.docx(body), {})
    return filled.paragraphs(filled.part(content))


_SENTENCE = documents.paragraph_run("Rent is due monthly.")
_PARAGRAPH = documents.paragraph("Rent is due monthly.")
_TABLE = f"<w:tbl><w:tr><w:tc>{_PARAGRAPH}</w:tc></w:tr></w:tbl>"
_NAMED = documents.paragraph("{{tenant}}")


@pytest.mark.parametrize(
    "body",
    [
        f"<w:p>{_wrapper(_SENTENCE)}</w:p>",
        _wrapper(_PARAGRAPH),
        _wrapper(_TABLE),
        _wrapper(_TABLE, lock="contentLocked"),
        _wrapper(_wrapper(_PARAGRAPH, number=1)),
    ],
    ids=["words", "paragraph", "table", "locked-table", "nested"],
)
def test_keeps_the_words_of_a_wrapper(body: str) -> None:
    """Checks that a wrapper is no field and that nothing is reported."""
    document = body + _NAMED

    assert _identifiers(document) == ["name:tenant"]
    assert not _notices(document)
    assert _left_blank(document) == ["Rent is due monthly.", ""]


@pytest.mark.parametrize(
    "lock", ["", "contentLocked", "sdtContentLocked"], ids=str
)
def test_fills_names_inside_a_wrapper(lock: str) -> None:
    """Checks that Google's lock does not stop a name from being filled."""
    table = f"<w:tbl><w:tr><w:tc>{_NAMED}</w:tc></w:tr></w:tbl>"
    body = _wrapper(table, lock=lock)

    content = filled.fill(documents.docx(body), {"name:tenant": "Ann"})

    assert filled.paragraphs(filled.part(content)) == ["Ann"]


def test_fills_a_name_that_starts_before_a_wrapper() -> None:
    """Checks that a wrapper does not split a name."""
    middle = _wrapper(documents.paragraph_run("_na"))
    start = documents.paragraph_run("{{tenant")
    end = documents.paragraph_run("me}} pays.")
    body = f"<w:p>{start}{middle}{end}</w:p>"

    content = filled.fill(documents.docx(body), {"name:tenant name": "Ann"})

    assert filled.paragraphs(filled.part(content)) == ["Ann pays."]


@pytest.mark.parametrize(
    ("control", "identifier"),
    [
        (
            documents.control(tag="goog_rdk_0", title="Clause"),
            "name:goog rdk 0",
        ),
        (
            documents.control(
                documents.choices("dropDownList", ("Done", "Done")),
                tag="goog_rdk_0",
            ),
            "name:goog rdk 0",
        ),
        (
            documents.control(documents.DATE, tag="goog_rdk_0"),
            "name:goog rdk 0",
        ),
        (
            documents.control(documents.CHECKBOX, tag="goog_rdk_0"),
            "name:goog rdk 0",
        ),
        (documents.control(tag="goog_rdk_end"), "name:goog rdk end"),
    ],
    ids=["titled", "list", "date", "checkbox", "other-tag"],
)
def test_other_controls_with_such_tags_are_fields(
    control: str, identifier: str
) -> None:
    """Checks which controls are not wrappers."""
    assert _identifiers(f"<w:p>{control}</w:p>") == [identifier]


def test_a_control_around_wrapped_words_is_a_field() -> None:
    """Checks that a wrapper is not a control inside another."""
    inner = _wrapper(_SENTENCE)
    clause = documents.control(content=inner, tag="clause")
    body = f"<w:p>{clause}</w:p>"

    assert _identifiers(body) == ["name:clause"]
    content = filled.fill(documents.docx(body), {"name:clause": "None."})
    assert filled.paragraphs(filled.part(content)) == ["None."]


def test_a_lock_around_a_wrapper_counts() -> None:
    """Checks that only the wrapper's own lock is passed over."""
    locked = documents.control(
        content=_wrapper(_PARAGRAPH), tag="clause", lock="contentLocked"
    )
    named = documents.control(
        content=_wrapper(_NAMED, number=1), tag="terms", lock="contentLocked"
    )

    assert _notices(locked + named + documents.paragraph("{{date}}")) == [
        (Notice.LOCKED_CONTENT, "Clause"),
        (Notice.LOCKED_CONTENT, "tenant"),
    ]


def test_a_control_around_deleted_wrapped_words_is_left_out() -> None:
    """Checks that tracked changes can remove all that a control holds."""
    deleted = '<w:del w:id="1"><w:r><w:delText>Old.</w:delText></w:r></w:del>'
    inner = _wrapper(deleted)
    clause = documents.control(content=inner, tag="clause")
    body = f"<w:p>{clause}</w:p>"

    assert _identifiers(body + _NAMED) == ["name:tenant"]


def test_a_group_with_such_a_tag_is_no_wrapper() -> None:
    """Checks that a control around a tagged group does not replace it."""
    group = documents.control(
        "<w:group/>", documents.paragraph("Fixed."), tag="goog_rdk_1"
    )
    body = documents.control(content=group, tag="clause") + _NAMED

    assert _identifiers(body) == ["name:tenant"]
    assert _left_blank(body) == ["Fixed.", ""]


def test_an_empty_title_is_no_title() -> None:
    """Checks a wrapper whose title has nothing in it."""
    wrapper = documents.control('<w:alias w:val=""/>', tag="goog_rdk_0")

    assert _identifiers(f"<w:p>{wrapper}</w:p>" + _NAMED) == ["name:tenant"]


@pytest.mark.parametrize(
    "kind",
    ["<w:picture/>", "<w15:repeatingSection/>"],
    ids=["picture", "repeating-section"],
)
def test_a_kind_that_cannot_be_filled_is_no_wrapper(kind: str) -> None:
    """Checks that such a control is still reported."""
    control = documents.control(kind, tag="goog_rdk_0")
    body = f"<w:p>{control}</w:p>" + _NAMED

    assert _notices(body) == [(Notice.UNSUPPORTED_CONTROL, "Goog rdk 0")]
