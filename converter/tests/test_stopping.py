"""When a conversion ends early, and when the converter itself does."""

from collections.abc import Callable
from concurrent import futures
import time

import containers
import steps


def _then_ordinary(
    *before: dict[str, object],
) -> list[dict[str, object]]:
    """Runs steps, then an ordinary document that must succeed.

    Returns:
        What the app saw at the steps between.
    """
    with containers.Converter() as converter:
        results = converter.results([steps.accept(), *before, steps.convert()])
        assert converter.restarts() == 0
    assert results[-1]["answer"] == "done"
    return results[1:-1]


def _run_beside(
    converter: containers.Converter, over: Callable[[], bool]
) -> None:
    while not over():
        containers.run("exec", converter.name, "true")


def test_stop_ends_the_conversion() -> None:
    """The answer comes at once, long before the conversion would end."""
    results = _then_ordinary(
        steps.start("sleep", seconds=15),
        steps.sleep(1),
        steps.send("stop\n"),
        steps.answer(),
    )
    assert results[-1]["answer"] == "failed"
    assert results[-1]["ready"]


def test_late_stop_does_not_lose_the_next_document() -> None:
    """A "stop" after the answer is ignored."""
    results = _then_ordinary(steps.convert(), steps.send("stop\n"))
    assert results[0]["answer"] == "done"


def test_anything_else_while_converting_ends_the_connection() -> None:
    """Only "stop" may arrive during a conversion."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                steps.start("sleep", seconds=15),
                steps.sleep(1),
                steps.send("convert 1\n"),
                steps.line(),
                steps.accept(),
                steps.convert(),
            ]
        )
    assert results[4]["line"] is None
    assert steps.number(results[4], "seconds") < 3
    assert results[-1]["answer"] == "done"


def test_lost_connection_ends_the_conversion_and_connects_again() -> None:
    """The converter does not finish a document that nobody waits for."""
    with containers.Converter() as converter:
        results = converter.results(
            [
                steps.accept(),
                steps.start("sleep", seconds=15),
                steps.sleep(1),
                steps.drop(),
                steps.accept(),
                steps.convert(),
            ]
        )
    assert results[4]["line"] == "ready"
    assert steps.number(results[4], "seconds") < 4
    assert results[-1]["answer"] == "done"


def test_time_limit_ends_the_conversion() -> None:
    """A conversion just under the limit succeeds, and one just over fails."""
    results = _then_ordinary(
        steps.convert("sleep", seconds=19),
        steps.convert("sleep", seconds=21),
    )
    assert [result["answer"] for result in results] == ["done", "failed"]
    assert 20 <= steps.number(results[1], "seconds") < 21


def test_crash_fails() -> None:
    """A PDF from a program that ends badly is not passed on."""
    results = _then_ordinary(steps.convert("crash"))
    assert results[0]["answer"] == "failed"


def test_using_up_the_memory_fails() -> None:
    """The system ends the program, not the service."""
    results = _then_ordinary(steps.convert("memory"))
    assert results[0]["answer"] == "failed"


def test_connects_again_after_the_app_restarts() -> None:
    """A second app's side finds the converter again."""
    with containers.Converter() as converter:
        for _ in range(2):
            results = converter.results([steps.accept(), steps.convert()])
            assert results[1]["answer"] == "done"
        assert converter.restarts() == 0


def test_container_stops_within_two_seconds() -> None:
    """The service acts on the runtime's stop signal while it waits."""
    with containers.Converter() as converter:
        converter.results([steps.accept(), steps.convert()])
        assert converter.stop() < 2


def test_container_stops_within_two_seconds_while_converting() -> None:
    """A running conversion does not hold the signal back."""
    with (
        containers.Converter() as converter,
        futures.ThreadPoolExecutor() as pool,
    ):
        app = pool.submit(
            converter.results,
            [
                steps.accept(),
                steps.start("sleep", seconds=15),
                steps.line(),
            ],
        )
        time.sleep(4)
        assert converter.stop() < 2
        assert app.result()[-1]["line"] is None


def test_commands_run_beside_the_service_lose_no_document() -> None:
    """Such a command, a health check say, may refuse the service's signal."""
    documents = 200
    with (
        containers.Converter() as converter,
        futures.ThreadPoolExecutor() as pool,
    ):
        app = pool.submit(
            converter.results,
            [steps.accept(), *[steps.convert()] * documents],
            400,
        )
        commands = [
            pool.submit(_run_beside, converter, app.done) for _ in range(3)
        ]
        failure = app.exception()
        assert failure is None, (converter.logs(), failure)
        assert converter.restarts() == 0, converter.logs()
    for command in commands:
        command.result()
    answers = [result["answer"] for result in app.result()[1:]]
    assert answers == ["done"] * documents
