"""Tests filling a document in a process of its own, and its turn."""

import asyncio
import json
import pathlib
import sys
import uuid

import asgi
import documents
import fastapi
import pytest
from starlette import requests
from starlette import types

from app import api_models
from app import errors
from app.processing import checking
from app.processing import document_maker
from app.processing import work_queue
from app.word import check
from app.word import fill
from app.word import results
from app.word.filling import order
from app.word.filling import prepare

Code = api_models.ErrorCode
PROBES = pathlib.Path(__file__).resolve().parents[1] / "helpers/word/probes.py"
GOOD = documents.docx(documents.paragraph("{{name}}"))
PATH = f"/api/templates/{uuid.uuid4()}/documents"
NOTHING = order.Order(values={}, kinds={}, dates=[])
BROKEN: dict[str, str | bytes] = {"word/document.xml": "<broken"}
# Long enough that a loaded computer still starts a process in time.
SECONDS = 30.0


def _probe(name: str) -> tuple[str, ...]:
    return (sys.executable, "-B", str(PROBES), name)


def _fill(
    content: bytes,
    written: order.Order = NOTHING,
    command: tuple[str, ...] = checking.FILL_COMMAND,
) -> bytes:
    programs = checking.DocumentPrograms(seconds=SECONDS, fill_command=command)
    return asyncio.run(programs.fill(content, written))


def test_fills_in_another_process() -> None:
    """Checks the real program, which warms up before it limits itself."""
    scan = check.examine(GOOD)
    assert isinstance(scan, results.Accepted)

    made = _fill(GOOD, prepare.make(scan, {"name:name": "Ann"}))

    assert made.startswith(b"PK")


def test_passes_on_why_a_document_cannot_be_filled() -> None:
    """Checks a refusal from the real program."""
    with pytest.raises(errors.RefusedError) as refusal:
        _fill(b"not a zip file")

    assert refusal.value.code == Code.CHECK_FAILED


@pytest.mark.skipif(sys.platform != "linux", reason="Linux limits")
def test_refuses_a_filling_that_needs_too_much_memory() -> None:
    """Checks running out of memory under the filter, while filling."""
    content = documents.docx(documents.paragraph("{{name}}") * 40_000)
    scan = check.examine(content)
    assert isinstance(scan, results.Accepted)
    little = _probe("fill-little-memory")
    # There is enough to read the file and write short text. A tab becomes an
    # element of its own in each place, which takes twice as much.
    short = prepare.make(scan, {"name:name": "a"})
    long = prepare.make(scan, {"name:name": "a\tb"})
    assert _fill(content, short, little).startswith(b"PK")

    with pytest.raises(errors.RefusedError) as refusal:
        _fill(content, long, little)

    assert refusal.value.code == Code.CONTENTS_TOO_LARGE


@pytest.mark.parametrize(
    "name", ["crash", "garbage", "nothing", "accepted", "failed-exit", "flood"]
)
def test_refuses_a_filling_that_goes_wrong(name: str) -> None:
    """Checks every answer that is neither a package nor a refusal."""
    with pytest.raises(errors.RefusedError) as refusal:
        _fill(GOOD, command=_probe(name))

    assert refusal.value.code == Code.CHECK_FAILED
    assert "filled" in refusal.value.message


def test_says_that_a_damaged_file_is_damaged() -> None:
    """Checks the answer of the program itself."""
    answer: object = json.loads(
        fill.make(fill.request(documents.docx(parts=BROKEN), NOTHING))
    )

    assert isinstance(answer, dict)
    assert answer["code"] == "damaged_file"


def _queue(at_once: int = 1, places: int = 1) -> work_queue.WorkQueue:
    return work_queue.WorkQueue(
        at_once=at_once,
        places=places,
        wait_seconds=0.1,
        busy=document_maker.BUSY,
    )


@pytest.mark.parametrize(("at_once", "places"), [(1, 0), (0, 1)])
def test_is_busy_without_a_place_or_turn(at_once: int, places: int) -> None:
    """Checks the queue's refusal."""

    async def stays() -> types.Message:
        await asyncio.Event().wait()
        raise AssertionError("The client stays.")

    async def hold() -> None:
        request = fastapi.Request({"type": "http", "headers": []}, stays)
        async with _queue(at_once, places).hold(request):
            pass

    with pytest.raises(errors.RefusedError) as refusal:
        asyncio.run(hold())

    assert refusal.value.code == Code.SERVER_BUSY


def test_does_no_work_for_a_client_that_has_left(
    tmp_path: pathlib.Path,
) -> None:
    """Checks that the request still hears of a disconnection."""
    messages: list[types.Message] = [
        {"type": "http.request", "body": b'{"format":"word","answers": {}}'},
        {"type": "http.disconnect"},
    ]

    status, _, _ = asgi.upload(
        tmp_path,
        {"host": "localhost", "content-type": "application/json"},
        iter(messages),
        path=PATH,
    )

    # Without the disconnection, the unknown template would be a 404.
    assert status == 400


def test_a_client_that_left_gets_no_turn() -> None:
    """Checks the queue itself."""

    async def left() -> types.Message:
        return {"type": "http.disconnect"}

    async def hold() -> None:
        request = fastapi.Request({"type": "http", "headers": []}, left)
        async with _queue().hold(request):
            pass

    with pytest.raises(requests.ClientDisconnect):
        asyncio.run(hold())
