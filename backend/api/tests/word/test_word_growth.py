"""Tests that checking and filling do not slow down with larger documents.

Times differ between computers and runs. So one test counts the lines of the
app's code that run. It cannot see what a library does in one line, so another
compares the times of two sizes, with much room.
"""

from collections.abc import Callable, Iterable, Iterator
import contextlib
import pathlib
import sys
import time
import types
from typing import NamedTuple

import documents
import filled
import pytest

from app import word
from app.word import check
from app.word import results

_WORD_FOLDER = str(pathlib.Path(word.__file__).parent)
_FEW = 100
# Fewer than the fields that a document may have.
_MANY = 400
# The larger document has four times as much. Work that grew with the square of
# the size would take 16 times as long.
_TIMES_LARGER = 4
_MOST_TIMES_LONGER = 8
_ATTEMPTS = 3


def _control(kind: str, tag: str, content: str | None = None) -> str:
    return f"<w:p>{documents.control(kind, content, tag)}</w:p>"


_LIST = documents.choices("dropDownList", ("Red", "r"))
_BOOKMARK = '<w:bookmarkStart w:id="1" w:name="b"/>'
_WORD_FIELD = (
    '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
    "<w:r><w:instrText> PAGE </w:instrText></w:r>"
    '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
)


class _Repeated(NamedTuple):
    """Something that a document has many of.

    Attributes:
        build: Makes one, given its number.
        most_lines: About twice the lines that check and fill one now. Raise it
            only with a reason.
    """

    build: Callable[[int], str]
    most_lines: int


_REPEATED = {
    "field": _Repeated(
        lambda number: _control(documents.TEXT, f"field {number}"), 1_500
    ),
    "name": _Repeated(
        lambda _: documents.paragraph("Dear {{", "name", "}}"), 1_400
    ),
    "text": _Repeated(lambda _: _control(documents.TEXT, "text"), 1_300),
    "date": _Repeated(lambda _: _control(documents.DATE, "date"), 1_500),
    "list": _Repeated(lambda _: _control(_LIST, "list"), 1_400),
    "checkbox": _Repeated(lambda _: _control(documents.CHECKBOX, "box"), 1_300),
    "paragraph": _Repeated(
        lambda _: documents.paragraph("Rent is due monthly."), 350
    ),
    "symbol": _Repeated(
        lambda _: documents.paragraph("\u2610 Yes  \u2611 No"), 600
    ),
    "locked": _Repeated(
        lambda _: documents.control(documents.TEXT, lock="contentLocked"), 600
    ),
    "word-field": _Repeated(lambda _: f"<w:p>{_WORD_FIELD}</w:p>", 2_800),
    "change": _Repeated(
        lambda number: (
            f'<w:p><w:ins w:id="{number}" w:author="a">{_WORD_FIELD}</w:ins>'
            "</w:p>"
        ),
        3_200,
    ),
    "bookmark": _Repeated(
        lambda _: _control(documents.TEXT, "mark", _BOOKMARK), 1_300
    ),
}


def _document(names: Iterable[str], count: int) -> bytes:
    """Builds a document with a number of each of the named things.

    Returns:
        The file.
    """
    body = "".join(
        _REPEATED[name].build(number % _MANY)
        for name in names
        for number in range(count)
    )
    return documents.docx(documents.paragraph("{{first}}") + body)


def _check_and_fill(content: bytes) -> None:
    found = check.examine(content)
    assert isinstance(found, results.Accepted), found
    ticks: dict[str, str | bool] = {
        field.root.id: True
        for field in found.fields
        if field.root.type == "checkbox"
    }
    # The copy for a PDF takes every step of the Word file, and one more.
    filled.fill(content, ticks, for_pdf=True)


@contextlib.contextmanager
def _counting() -> Iterator[list[int]]:
    """Counts the lines of `app.word` that run in the block.

    Yields:
        A list with the count so far.
    """
    counted = [0]
    monitoring = sys.monitoring
    tool = monitoring.PROFILER_ID

    def count(code: types.CodeType, _: int) -> object:
        if not code.co_filename.startswith(_WORD_FOLDER):
            return monitoring.DISABLE
        counted[0] += 1
        return None

    monitoring.use_tool_id(tool, "line count")
    monitoring.register_callback(tool, monitoring.events.LINE, count)
    monitoring.set_events(tool, monitoring.events.LINE)
    try:
        yield counted
    finally:
        monitoring.free_tool_id(tool)


@pytest.mark.parametrize("name", _REPEATED)
def test_takes_the_same_work_for_each(name: str) -> None:
    """Checks that one thing takes no more work among many than among few."""
    lines = {}
    for count in (_FEW, _MANY):
        content = _document([name], count)
        with _counting() as counted:
            _check_and_fill(content)
        lines[count] = counted[0] / count

    assert lines[_MANY] < 1.1 * lines[_FEW]
    assert lines[_FEW] < _REPEATED[name].most_lines


def _one_paragraph(names: int) -> bytes:
    """Builds a document with many names in one paragraph.

    Returns:
        The file.
    """
    return documents.docx(documents.paragraph(*["{{name}}"] * names))


def _one_run(symbols: int) -> bytes:
    """Builds a document with many symbols in one run.

    Returns:
        The file.
    """
    return documents.docx(
        documents.paragraph("{{name}}")
        + documents.paragraph("\u2610\u2611" * symbols)
    )


def _seconds(content: bytes) -> float:
    """Checks and fills a document.

    Returns:
        The processor time that it took.
    """
    started = time.process_time()
    _check_and_fill(content)
    return time.process_time() - started


@pytest.mark.parametrize(
    ("build", "count"),
    [
        pytest.param(lambda count: _document(_REPEATED, count), 250, id="all"),
        pytest.param(_one_paragraph, 500, id="one paragraph"),
        pytest.param(_one_run, 2_000, id="one run"),
    ],
)
def test_takes_time_in_step_with_the_size(
    build: Callable[[int], bytes], count: int
) -> None:
    """Checks that no library call slows down with the size.

    A busy computer can spoil one attempt, but a real slowdown spoils all.
    """
    small, large = build(count), build(_TIMES_LARGER * count)
    times_longer = (_seconds(large) / _seconds(small) for _ in range(_ATTEMPTS))

    assert any(times < _MOST_TIMES_LONGER for times in times_longer)
