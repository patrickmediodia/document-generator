"""Tests controls that share a tag but not a title."""

import documents
import pytest

from app import api_models
from app.word import check
from app.word import results
from app.word.values import date_starts

_Code = api_models.NoticeCode
_MESSAGE = (
    "{} have the same tag, so they are one field with one answer. To keep "
    "them apart, give each its own tag in Word (Developer, Properties), then "
    "upload the document again."
)


def _titled(
    title: str, tag: str = "address", kind: str = documents.TEXT, text: str = ""
) -> str:
    content = documents.paragraph_run(text) if text else ""
    control = documents.control(kind, content, tag=tag, title=title)
    return f"<w:p>{control}</w:p>"


def _scan(body: str) -> results.Accepted:
    scan = check.examine(documents.docx(body))
    assert isinstance(scan, results.Accepted), scan
    return date_starts.settle(scan)


def _labels(body: str) -> list[str]:
    return [field.root.label for field in _scan(body).fields]


def _notices(body: str) -> list[tuple[api_models.NoticeCode, str]]:
    return [(n.code, n.message) for n in _scan(body).notices]


def _quoted(*titles: str) -> str:
    quoted = [f"\u201c{title}\u201d" for title in titles]
    before = ", ".join(quoted[:-1])
    return f"{before} and {quoted[-1]}"


def test_two_titles_make_one_field_with_both_and_a_notice() -> None:
    """Checks the label and the notice."""
    body = _titled("Street") + _titled("City")

    assert _labels(body) == ["Street / City"]
    assert _notices(body) == [
        (_Code.DIFFERING_TITLES, _MESSAGE.format(_quoted("Street", "City")))
    ]


def test_only_the_first_three_titles_are_kept() -> None:
    """Checks the limit on titles."""
    body = "".join(map(_titled, ("One", "Two", "Three", "Four")))

    assert _labels(body) == ["One / Two / Three"]
    assert _notices(body) == [
        (
            _Code.DIFFERING_TITLES,
            _MESSAGE.format(_quoted("One", "Two", "Three")),
        )
    ]


def test_titles_are_in_the_order_of_the_document() -> None:
    """Checks a title that is met before an earlier one."""
    nested = documents.control(
        content=documents.control(
            documents.TEXT, "", tag="address", title="Street"
        ),
        tag="outer",
    )
    body = f"<w:p>{nested}</w:p>" + _titled("City")

    assert _labels(body) == ["Street / City"]


@pytest.mark.parametrize(
    "other",
    ["", "street name", "STREET_NAME", "  Street   name "],
    ids=["no title", "capitals", "underscores", "spaces"],
)
def test_the_same_title_gives_no_notice(other: str) -> None:
    """Checks titles that count as one, and places without one."""
    body = _titled("Street name") + _titled(other) + "{}"
    body = body.format(documents.paragraph("{{address}}"))

    assert _labels(body) == ["Street name"]
    assert _notices(body) == []


@pytest.mark.parametrize("kind", [documents.TEXT, documents.DATE])
def test_it_takes_the_place_of_the_empty_start_notice(kind: str) -> None:
    """Checks that a field gets one notice about its texts."""
    body = _titled("Start", kind=kind, text="one") + _titled(
        "End", kind=kind, text="two"
    )

    assert [code for code, _ in _notices(body)] == [_Code.DIFFERING_TITLES]
