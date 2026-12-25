"""Emptying after a document that left as much as it could."""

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


def test_slow_emptying_restarts_until_it_is_done() -> None:
    """Past its time the service ends, and each start gets further."""
    with (
        containers.Converter() as converter,
        futures.ThreadPoolExecutor() as pool,
    ):
        app = pool.submit(
            converter.results,
            [
                steps.accept(),
                steps.convert(
                    "fill", place="/dev/shm", files=300_000, seconds=10
                ),
                steps.accept(300),
                steps.convert(),
            ],
            seconds=420,
        )
        # The stand-in has made its files by now, and waits.
        time.sleep(7)
        converter.slow_down()
        results = app.result()
        assert converter.restarts() >= 1
    assert results[1]["answer"] == "closed", results[1]
    assert results[-1]["answer"] == "done", results
