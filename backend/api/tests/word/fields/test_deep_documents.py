"""Tests that deep nesting does not multiply the work of finding places."""

from collections.abc import Callable
import sys
import types

import documents
from lxml import etree

from app.word.fields import equation_text
from app.word.fields import place_finder

_MATH = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
_DEPTH = 200


def _nested(content: str, depth: int) -> str:
    return '<w:ins w:id="1">' * depth + content + "</w:ins>" * depth


def _steps(module: types.ModuleType, work: Callable[[], object]) -> int:
    """Counts how often a module's functions and generators are run.

    Returns:
        The count, with one for each time a generator goes on.
    """
    count = 0

    def profile(frame: types.FrameType, event: str, _: object) -> None:
        nonlocal count
        if event == "call" and frame.f_code.co_filename == module.__file__:
            count += 1

    before = sys.getprofile()
    sys.setprofile(profile)
    try:
        work()
    finally:
        sys.setprofile(before)
    return count


def _equation_steps(depth: int) -> int:
    brackets = "<m:d><m:e/></m:d>" * 2_000
    namespaces = f"{_MATH} {documents.NAMESPACES}"
    equation = etree.fromstring(
        f"<m:oMath {namespaces}>{_nested(brackets, depth)}</m:oMath>"
    )
    return _steps(equation_text, lambda: list(equation_text.find(equation)))


def test_reads_a_deep_equation_once() -> None:
    """Checks that text is not passed up through each level."""
    shallow = _equation_steps(1)

    assert _equation_steps(_DEPTH) < 2 * shallow


def test_passes_each_place_through_one_step_for_each_level() -> None:
    """Checks that looking for equations adds no level to the walk."""
    places = 100
    controls = documents.control(documents.TEXT, tag="a") * places
    root = etree.fromstring(documents.part("body", _nested(controls, _DEPTH)))

    steps = _steps(place_finder, lambda: list(place_finder.find([root])))

    assert steps < 1.5 * places * _DEPTH
