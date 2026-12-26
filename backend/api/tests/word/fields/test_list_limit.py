"""Tests how many list options the fields of a document may have together."""

from collections.abc import Sequence

import documents
import pytest

from app import api_models
from app.word import check
from app.word import results

_LIMIT = 20_000


def _list(tag: str, size: int) -> str:
    names = (f"o{number}" for number in range(size))
    listed = documents.choices("dropDownList", *((n, n) for n in names))
    return f"<w:p>{documents.control(listed, tag=tag)}</w:p>"


def _examine(controls: Sequence[str]) -> results.Result:
    return check.examine(documents.docx("".join(controls)))


@pytest.mark.parametrize(
    "lists",
    [
        [("a", _LIMIT)],
        [("a", _LIMIT // 2), ("b", _LIMIT // 2)],
        # One field in two places gives its list once.
        [("a", _LIMIT), ("a", _LIMIT)],
    ],
    ids=["one", "two", "repeated"],
)
def test_accepts_options_at_the_limit(lists: list[tuple[str, int]]) -> None:
    """Checks exactly as many options as a template may hold."""
    result = _examine([_list(tag, size) for tag, size in lists])

    assert isinstance(result, results.Accepted)


@pytest.mark.parametrize(
    "lists",
    [
        [("a", _LIMIT + 1)],
        [("a", _LIMIT // 2), ("b", _LIMIT // 2 + 1)],
        [("a", _LIMIT), ("b", 1)],
    ],
    ids=["one", "two", "last"],
)
def test_refuses_options_over_the_limit(lists: list[tuple[str, int]]) -> None:
    """Checks one option too many, in one field or over several."""
    result = _examine([_list(tag, size) for tag, size in lists])

    assert isinstance(result, results.Refused)
    assert result.code == api_models.ErrorCode.CONTENTS_TOO_LARGE
    assert "20,000 list options" in result.message
    assert "Shorten" in result.message
