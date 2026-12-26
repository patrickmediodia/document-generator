"""Emptying after a document that left as much as it could."""

from collections.abc import Callable
from concurrent import futures
import json
import time

import containers
import pytest
import steps

PLACES = ("/tmp", "/dev/shm")


def _left_and_emptied(document: dict[str, object]) -> None:
    """Converts the document, then looks for what it left."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                document,
                steps.convert("list_places"),
                steps.convert(),
            ]
        )
        assert converter.restarts() == 0, converter.logs()
    assert [result["answer"] for result in results[1:]] == ["done"] * 3
    assert json.loads(str(results[1]["text"])[5:]) == {}, "not all was made"
    assert json.loads(str(results[2]["text"])[5:]) == {"found": {}}


@pytest.mark.parametrize("place", PLACES)
def test_very_deep_tree(place: str) -> None:
    """Depth costs no memory and no open files."""
    _left_and_emptied(steps.convert("deep", place=place, depth=100_000))


@pytest.mark.parametrize("place", PLACES)
def test_long_names_many_files_and_odd_entries(place: str) -> None:
    """Paths past the system's limit, 100,000 files and closed folders."""
    _left_and_emptied(steps.convert("awkward", place=place, files=100_000))


def _wait_for(condition: Callable[[], bool], seconds: float) -> bool:
    """Asks again and again, until it holds or the time is over.

    Returns:
        Whether it holds.
    """
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.2)
    return True


def test_slow_emptying_restarts_until_it_is_done() -> None:
    """Past its time the service ends, and the next start goes on."""
    files = 300_000
    with (
        containers.Converter() as converter,
        futures.ThreadPoolExecutor() as pool,
    ):
        app = pool.submit(
            converter.results,
            [
                steps.accept(),
                steps.convert(
                    "fill", place="/dev/shm", files=files, seconds=10
                ),
            ],
        )
        # The stand-in makes this file last, and then waits.
        last = f"/dev/shm/{files - 1}"
        made = _wait_for(lambda: converter.holds(last), 10)
        # The least that Docker allows. The fastest computer seen would need
        # about five times as long as the service has.
        converter.set_processors(0.01)
        first = app.result()[1]
        assert made, (first, converter.logs())
        assert first["answer"] == "closed", (first, converter.logs())
        back = _wait_for(
            lambda: converter.restarts() >= 1 and converter.runs(), 30
        )
        assert back, (first, converter.logs())
        converter.set_processors(2)
        # One run of the app's side, so that nothing empties the places again
        # between the first "ready" and the look at them.
        ready, listed, after = converter.results(
            [steps.accept(60), steps.convert("list_places"), steps.convert()]
        )
        assert ready.get("line") == "ready", (ready, converter.logs())
        assert listed["answer"] == "done", (listed, converter.logs())
        assert json.loads(str(listed["text"])[5:]) == {"found": {}}
        assert after["answer"] == "done", (after, converter.logs())
        assert "A place could not be emptied." in converter.logs()
