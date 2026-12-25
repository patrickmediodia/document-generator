"""A document that changes the service itself, through the same user."""

import json

import containers
import meddling
import pytest
import steps

# What must take effect on any kernel here, so that its test shows something.
ALWAYS = (
    "limit 1",  # File size.
    "limit 6",  # Processes.
    "limit 7",  # Open files.
    "limit 9",  # Memory addresses.
    "nice",
    "nice of the other thread",
    "nice of the user",
    "idle",
    "batch",
    "processors",
    "processors of the other thread",
    "disk priority",
)


@pytest.mark.parametrize(
    "kind",
    [f"limit {number}" for number in range(meddling.LIMITS)]
    + list(meddling.CHANGES),
)
def test_a_changed_service_starts_afresh(kind: str) -> None:
    """The document that changed it fails, and the next one works."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                steps.convert("meddle", kind=kind),
                steps.accept(10),
                steps.convert(),
            ]
        )
        restarts = converter.restarts()
    if results[1]["answer"] == "done" and kind not in ALWAYS:
        assert json.loads(str(results[1]["text"])[5:]) == {"changed": False}
        return
    assert results[1]["answer"] == "closed", results[1]
    assert restarts == 1
    assert results[-1]["answer"] == "done", results


@pytest.mark.parametrize("seconds", [0, 30], ids=["ends", "hangs"])
def test_a_starved_service_still_ends_the_others(seconds: int) -> None:
    """Its time limit holds, with 40 busy processes on its one processor."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                steps.convert("starve", spinners=40, seconds=seconds),
                steps.accept(120),
                steps.convert(),
            ]
        )
    assert results[1]["answer"] == "closed", results[1]
    assert float(str(results[1]["seconds"])) < 30, results[1]
    assert results[-1]["answer"] == "done", results


def test_cannot_change_the_memory_or_files_of_the_service() -> None:
    """The service forbids reading it, and its control groups are read-only."""
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), steps.convert("meddle_refused")]
        )
        assert converter.restarts() == 0
    said = json.loads(str(results[1]["text"])[5:])
    assert all(value.startswith("refused") for value in said.values()), said


def test_cannot_lower_the_service_through_its_session() -> None:
    """LibreOffice has a session of its own."""
    with containers.Converter() as converter:
        results = converter.results(
            [steps.accept(), steps.convert("lower_session")]
        )
    said = json.loads(str(results[1]["text"])[5:])
    assert said["after"] == said["before"]
