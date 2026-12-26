"""A program that stands for a LibreOffice taken over by a document."""

import json

import containers
import steps

PRIVATE_TEXT = "the-salary-is-90210"


def _seen(result: dict[str, object]) -> dict[str, object]:
    """Reads the report that the stand-in left in the PDF.

    Returns:
        The report.
    """
    assert result["answer"] == "done", result
    report: object = json.loads(str(result["text"]).removeprefix("%PDF-"))
    assert isinstance(report, dict)
    return report


def _then_ordinary(
    *documents: dict[str, object],
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Sends the documents, then an ordinary one that must succeed.

    Returns:
        What came back for each document, and the whole report.
    """
    with containers.Converter() as converter:
        report = converter.app([steps.accept(), *documents, steps.convert()])
        assert converter.restarts() == 0, converter.logs()
    results = report["results"]
    assert isinstance(results, list)
    assert results[-1]["answer"] == "done", results
    assert str(results[-1]["text"]).startswith("%PDF-")
    assert "forged" not in results[-1]["text"]
    return results[1:-1], report


def test_process_outside_its_group_is_ended() -> None:
    """Nothing but the service lives when the next document comes."""
    results, _ = _then_ordinary(
        steps.convert("outside_group"),
        steps.convert("find", backwards=PRIVATE_TEXT[::-1]),
    )
    assert _seen(results[1])["others"] == []


def test_named_pipe_instead_of_a_pdf_fails() -> None:
    """Opening it does not wait for a writer."""
    results, _ = _then_ordinary(steps.convert("pipe"))
    assert results[0]["answer"] == "failed"
    assert steps.number(results[0], "seconds") < 10


def test_link_instead_of_a_pdf_fails() -> None:
    """A link is not followed."""
    results, _ = _then_ordinary(steps.convert("link"))
    assert results[0]["answer"] == "failed"


def test_result_is_read_only_after_all_others_ended() -> None:
    """A process that holds the result is gone before it is opened."""
    results, _ = _then_ordinary(steps.convert("hold"))
    assert _seen(results[0]) == {}


def test_second_connection_never_gets_a_document() -> None:
    """The app's one connection stays with the service."""
    results, report = _then_ordinary(
        steps.convert("connect"), steps.convert("pipe")
    )
    assert _seen(results[0]) == {}
    assert results[1]["answer"] == "failed"
    assert steps.number(report, "refused") > 0


def test_cannot_stop_or_end_the_service() -> None:
    """Process 1 heeds no signal from inside."""
    results, _ = _then_ordinary(steps.convert("signal"))
    assert _seen(results[0])["SIGTERM"] == "allowed"


def test_cannot_read_the_service() -> None:
    """Its memory and open files are closed to its own user."""
    results, _ = _then_ordinary(steps.convert("read_service"))
    seen = _seen(results[0])
    assert set(seen) == {"memory", "variables", "files", "debugger"}
    assert all(str(said).startswith("refused") for said in seen.values()), seen


def test_cannot_write_to_the_shared_folder() -> None:
    """The folder of the socket is read-only for the converter."""
    results, _ = _then_ordinary(steps.convert("shared"))
    seen = _seen(results[0])
    assert len(seen) == 8
    assert all(str(said).startswith("refused") for said in seen.values()), seen


def test_cannot_reach_the_network() -> None:
    """There is only the loopback device."""
    results, _ = _then_ordinary(steps.convert("network"))
    seen = _seen(results[0])
    assert str(seen["address"]).startswith("refused")
    assert str(seen["name"]).startswith("refused")
    assert seen["devices"] == ["lo"]


def test_nothing_is_left_in_any_writable_place() -> None:
    """Every folder that took a file is empty of it afterwards."""
    results, _ = _then_ordinary(
        steps.convert("leave"),
        steps.convert("find", backwards=PRIVATE_TEXT[::-1]),
    )
    folders = _seen(results[0])["folders"]
    assert isinstance(folders, list)
    assert {"/tmp", "/dev/shm", "/dev/mqueue"} <= set(folders)
    assert _seen(results[1])["found"] == [], folders


def test_shared_memory_does_not_survive() -> None:
    """The service ends rather than keep it, and starts again clean."""
    for kind in ("memory", "queue", "semaphore"):
        with containers.Converter() as converter:
            results = converter.results(
                [
                    steps.accept(),
                    steps.convert("shared_memory", kind=kind),
                    steps.accept(),
                    steps.convert(),
                ]
            )
            assert converter.restarts() == 1, kind
        assert results[1]["answer"] == "closed", kind
        assert results[-1]["answer"] == "done", kind


def test_does_not_find_the_document_before_it() -> None:
    """No file of the last document is left to read."""
    results, _ = _then_ordinary(
        steps.convert("ok", secret=PRIVATE_TEXT),
        steps.convert("find", backwards=PRIVATE_TEXT[::-1]),
    )
    assert _seen(results[1])["found"] == []


def test_logs_hold_nothing_of_a_document() -> None:
    """Fixed sentences only, also when a conversion fails."""
    with containers.Converter() as converter:
        converter.results(
            [
                steps.accept(),
                steps.convert("crash", secret=PRIVATE_TEXT),
                steps.convert("link", secret=PRIVATE_TEXT),
                steps.send(f"{PRIVATE_TEXT}\n"),
                steps.line(),
                steps.accept(),
            ]
        )
        logs = converter.logs()
    assert "The connection ended." in logs
    assert PRIVATE_TEXT not in logs
