"""Tests checking a document in a process of its own, with real processes."""

import asyncio
from collections.abc import Awaitable, Callable
import ctypes
import errno
import json
import os
import pathlib
import subprocess
import sys
import zipfile

import apps
import documents
from fastapi import testclient
from lxml import etree
import pytest

from app import api_models
from app import errors
from app.processing import checking
from app.web import dependencies
from app.word import check
from app.word import results
from app.word import sample
from app.word.isolation import limits
from app.word.package import packages

Code = api_models.ErrorCode
PROBES = pathlib.Path(__file__).resolve().parents[1] / "helpers/word/probes.py"
GOOD = documents.docx(documents.paragraph("{{name}}"))
# Long enough that a loaded computer still starts a process in time.
SECONDS = 30.0


def _probe(name: str) -> tuple[str, ...]:
    return (sys.executable, "-B", str(PROBES), name)


def _check(
    content: bytes,
    command: tuple[str, ...] = checking.CHECK_COMMAND,
    seconds: float = SECONDS,
) -> results.Accepted:
    return asyncio.run(
        checking.DocumentPrograms(command, seconds).check(content)
    )


def _refusal(
    content: bytes,
    command: tuple[str, ...] = checking.CHECK_COMMAND,
    seconds: float = SECONDS,
) -> errors.RefusedError:
    with pytest.raises(errors.RefusedError) as caught:
        _check(content, command, seconds)
    return caught.value


def _observed(name: str, content: bytes = b"0") -> dict[str, object]:
    observed: object = json.loads(_refusal(content, _probe(name)).message)
    assert isinstance(observed, dict)
    return observed


def test_the_app_has_the_published_limits() -> None:
    """Checks the limits that other tests shorten."""
    assert checking.RUN_SECONDS == 10
    assert checking.MAX_RESULT_BYTES == 8 * 1024 * 1024
    assert limits.ADDRESS_SPACE_BYTES == 768 * 1024 * 1024
    assert limits.CPU_SECONDS == 12
    assert check.ALARM_SECONDS <= 15


def test_accepts_a_document_in_another_process() -> None:
    """Checks the real program, which warms up before it limits itself."""
    result = _check(GOOD)

    assert [field.root.id for field in result.fields] == ["name:name"]
    assert result.notices == []


def test_passes_on_why_a_document_is_refused() -> None:
    """Checks a refusal from the real program."""
    refused = _refusal(documents.docx(documents.paragraph("nothing")))

    assert refused.code == Code.NO_FIELDS


def test_the_built_in_sample_has_every_kind_of_field() -> None:
    """Checks what is used to warm up and to test the program at start."""
    result = check.examine(sample.build())

    assert isinstance(result, results.Accepted)
    assert {field.root.type for field in result.fields} == {
        "text",
        "date",
        "choice",
        "checkbox",
    }


def test_the_process_gets_an_empty_environment() -> None:
    """Checks that no setting or secret reaches a check."""
    assert _observed("environment") == {"environment": ""}


def test_the_process_writes_nothing_to_the_log(
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Checks that an error of a check, which can quote it, goes nowhere."""
    _check(b"0", _probe("complain"))

    assert "Secret" not in capfd.readouterr().err


@pytest.mark.skipif(sys.platform != "linux", reason="Linux limits")
def test_the_process_cannot_reach_anything(
    data_directory: pathlib.Path,
) -> None:
    """Checks the limits from inside, against a running app's memory."""
    secret = ctypes.create_string_buffer(b"secret!")
    application = apps.create(data_directory)
    with testclient.TestClient(application, base_url="http://localhost"):
        observed = _observed("attempts", str(ctypes.addressof(secret)).encode())

    assert observed == {
        "open": "EPERM",
        "socket": "EPERM",
        "fork": "EPERM",
        "thread": "RuntimeError",
        # Writing is allowed, so the limit on file size stops it.
        "write": "EFBIG",
        "memory": "EPERM",
    }


@pytest.mark.skipif(sys.platform != "linux", reason="Linux limits")
def test_the_process_limits_itself() -> None:
    """Checks the limits that hold beside the filter."""
    assert _observed("limits") == {
        "core": [1, 1],
        "cpu": [12, 12],
        "address_space": [768 * 1024 * 1024] * 2,
    }


@pytest.mark.parametrize("name", ["spin", "sleep"])
def test_stops_a_check_that_takes_too_long(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks the app's time limit, which acts before the process's own."""
    assert _refusal(GOOD, _probe(name), seconds=0.5).code == Code.CHECK_FAILED
    assert "stopped at its time limit" in caplog.text


@pytest.mark.parametrize(
    "name",
    [
        "crash",
        "failed-exit",
        "flood",
        "garbage",
        "nothing",
        "other-shape",
        "extra-key",
        "no-fields",
        "too-many-fields",
        "too-many-notices",
        "other-code",
        "long-message",
    ],
)
def test_does_not_trust_the_answer(name: str) -> None:
    """Checks a crash and answers that are too large or in another shape."""
    assert _refusal(GOOD, _probe(name)).code == Code.CHECK_FAILED


@pytest.mark.parametrize("name", ["accepted", "most"])
def test_accepts_an_answer_within_the_limits(name: str) -> None:
    """Checks the other side of the answer's limits."""
    assert _check(GOOD, _probe(name)).fields


def test_reads_an_answer_of_at_most_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks the size limit at its edge."""
    size = len(
        subprocess.run(
            _probe("accepted"), input=b"", capture_output=True, check=True
        ).stdout
    )
    monkeypatch.setattr(checking, "MAX_RESULT_BYTES", size)
    assert _check(GOOD, _probe("accepted")).fields

    monkeypatch.setattr(checking, "MAX_RESULT_BYTES", size - 1)
    assert _refusal(GOOD, _probe("accepted")).code == Code.CHECK_FAILED


@pytest.mark.skipif(sys.platform != "linux", reason="Linux limits")
def test_refuses_a_check_that_needs_too_much_memory() -> None:
    """Checks the memory limit."""
    assert _refusal(GOOD, _probe("allocate")).code == Code.CONTENTS_TOO_LARGE


@pytest.mark.skipif(sys.platform != "linux", reason="Linux limits")
def test_refuses_a_document_that_needs_too_much_memory() -> None:
    """Checks a document that the parser cannot hold within the limit."""
    # Reading this takes about 1 GB, well over the limit on any computer.
    dense = "<w:t/>a" * 2_900_000
    content = documents.docx(f"<w:p>{dense}</w:p>" + GOOD_BODY)

    assert _refusal(content).code == Code.CONTENTS_TOO_LARGE


GOOD_BODY = documents.paragraph("{{name}}")


@pytest.mark.skipif(sys.platform != "linux", reason="Linux limits")
def test_accepts_nothing_if_a_limit_cannot_be_set() -> None:
    """Checks a computer that already allows less than the limit."""
    assert _refusal(GOOD, _probe("low-limit")).code == Code.SERVER_BUSY


def test_is_busy_if_the_process_cannot_start(tmp_path: pathlib.Path) -> None:
    """Checks a program that is missing."""
    refused = _refusal(GOOD, (str(tmp_path / "missing"),))

    assert refused.code == Code.SERVER_BUSY


def test_the_next_check_works() -> None:
    """Checks that a failed check leaves nothing behind."""

    async def run() -> None:
        programs = checking.DocumentPrograms(_probe("crash"), SECONDS)
        with pytest.raises(errors.RefusedError):
            await programs.check(GOOD)
        assert (await checking.DocumentPrograms().check(GOOD)).fields

    asyncio.run(run())


def _recording[**P](
    start: Callable[P, Awaitable[asyncio.subprocess.Process]],
    started: list[asyncio.subprocess.Process],
) -> Callable[P, Awaitable[asyncio.subprocess.Process]]:
    """Wraps the call that starts a process, to keep what it started.

    Returns:
        The wrapped call.
    """

    async def record(
        *args: P.args, **options: P.kwargs
    ) -> asyncio.subprocess.Process:
        started.append(await start(*args, **options))
        return started[-1]

    return record


def test_cancelling_a_check_ends_its_process(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks a request that is abandoned."""
    started: list[asyncio.subprocess.Process] = []
    start = _recording(asyncio.create_subprocess_exec, started)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", start)

    async def run() -> None:
        programs = checking.DocumentPrograms(_probe("sleep"), SECONDS)
        running = asyncio.create_task(programs.check(GOOD))
        while not started:
            await asyncio.sleep(0.01)
        process = started[0]
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        assert process.returncode is not None
        with pytest.raises(ProcessLookupError):
            os.kill(process.pid, 0)

    asyncio.run(run())


@pytest.mark.skipif(sys.platform == "win32", reason="No alarm")
def test_a_check_nobody_waits_for_ends_by_itself() -> None:
    """Checks the process's own clock, with no app to stop it."""
    finished = subprocess.run(
        _probe("alarm"),
        input=GOOD,
        capture_output=True,
        check=False,
        timeout=SECONDS,
    )

    assert finished.returncode == -14


def test_the_app_does_not_start_if_the_sample_cannot_be_checked(
    data_directory: pathlib.Path,
) -> None:
    """Checks a broken checking program."""
    application = apps.create(data_directory)
    application.dependency_overrides[dependencies.get_check_command] = lambda: (
        _probe("crash")
    )

    client = testclient.TestClient(application)

    with pytest.raises(RuntimeError, match="sample"), client:
        pass


def test_reports_the_parser_running_out_of_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that lxml's memory error is not reported as damage."""

    def fail(*_: object) -> None:
        raise etree.XMLSyntaxError(
            "out of memory", etree.ErrorTypes.ERR_NO_MEMORY, 1, 1
        )

    monkeypatch.setattr(etree, "fromstring", fail)

    result = check.examine(GOOD)

    assert isinstance(result, results.Refused)
    assert result.code == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize(
    "error", [MemoryError(), OSError(errno.ENOMEM, "no memory")]
)
def test_reports_running_out_of_memory(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """Checks memory errors from outside the parser."""

    def fail(*_: object) -> None:
        raise error

    monkeypatch.setattr(zipfile.ZipFile, "open", fail)

    result = check.examine(GOOD)

    assert isinstance(result, results.Refused)
    assert result.code == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize("number", [errno.EMFILE, errno.ENFILE, errno.EPERM])
def test_does_not_report_a_limit_of_the_process_as_damage(
    number: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks what the process may not do, which says nothing of the file."""

    def fail(*_: object) -> None:
        raise OSError(number, "Not allowed")

    monkeypatch.setattr(zipfile.ZipFile, "open", fail)

    with pytest.raises(OSError):
        packages.open_package(GOOD)


def test_stops_a_slow_document_at_the_time_limit() -> None:
    """Checks a small file that the real program needs many seconds for."""
    run = documents.paragraph_run("{{a}}" * 1_300_000)
    content = documents.docx(f"<w:p>{run * 3}</w:p>")

    assert len(content) < 100_000
    assert _refusal(content, seconds=1.0).code == Code.CHECK_FAILED
