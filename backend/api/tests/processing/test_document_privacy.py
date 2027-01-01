"""Tests that no answer reaches a log, a data file or an error message."""

from collections.abc import Callable
import logging
import pathlib
import sys

import apps
import documents
from fastapi import testclient
import httpx2
import pytest

from app.processing import checking
from app.web import dependencies

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_Send = Callable[[testclient.TestClient, str], httpx2.Response]
MARK = "marked4711"
PROBES = pathlib.Path(__file__).resolve().parents[1] / "helpers/word/probes.py"
LETTER = documents.docx(
    documents.paragraph("{{name}}")
    + "<w:p>"
    + documents.control(documents.DATE, tag="day")
    + "</w:p>"
)


def _probe(name: str) -> tuple[str, ...]:
    return (sys.executable, "-B", str(PROBES), name)


# Long enough that a loaded computer still starts a process in time.
_CRASHES = checking.DocumentPrograms(fill_command=_probe("crash"), seconds=30)
_HANGS = checking.DocumentPrograms(fill_command=_probe("sleep"), seconds=5)
_GARBLES = checking.DocumentPrograms(fill_command=_probe("garbage"), seconds=30)


def _post(
    application_directory: pathlib.Path,
    send: _Send,
    programs: checking.DocumentPrograms | None,
) -> httpx2.Response:
    application = apps.create(application_directory)
    if programs is not None:
        application.dependency_overrides[dependencies.get_document_programs] = (
            lambda: programs
        )
    with testclient.TestClient(
        application, base_url="http://localhost", raise_server_exceptions=False
    ) as client:
        uploaded: object = client.post(
            "/api/templates?filename=a.docx",
            content=LETTER,
            headers={"content-type": DOCX},
        ).json()
        assert isinstance(uploaded, dict)
        identifier = str(uploaded["id"])
        return send(client, f"/api/templates/{identifier}/documents")


def _answers(
    answers: object,
) -> _Send:
    return lambda client, path: client.post(
        path, json={"format": "word", "answers": answers}
    )


def _body(
    content: str,
) -> _Send:
    return lambda client, path: client.post(
        path, content=content, headers={"content-type": "application/json"}
    )


@pytest.mark.parametrize(
    ("request_made", "status"),
    [
        ((_answers({"name:name": MARK}), None), 200),
        ((_answers({MARK: MARK}), None), 422),
        ((_answers({"name:day": MARK}), None), 422),
        ((_answers({"name:name": MARK * 1_001}), None), 413),
        ((_answers({"name:name": MARK * 200_000}), None), 413),
        ((_answers({"name:name": [MARK]}), None), 422),
        (
            (
                _body(f'{{"format":"word","answers": {{"name:name": "{MARK}"'),
                None,
            ),
            422,
        ),
        ((_answers({"name:name": MARK}), _CRASHES), 422),
        ((_answers({"name:name": MARK}), _HANGS), 422),
        ((_answers({"name:name": MARK}), _GARBLES), 422),
    ],
    ids=[
        "success",
        "unknown",
        "date",
        "too-long",
        "too-large",
        "shape",
        "not-json",
        "crash",
        "timeout",
        "garbled",
    ],
)
def test_keeps_no_answer(
    data_directory: pathlib.Path,
    request_made: tuple[_Send, checking.DocumentPrograms | None],
    status: int,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Checks the logs, the output, the data files and the error."""
    caplog.set_level(logging.DEBUG)

    response = _post(data_directory, *request_made)

    assert response.status_code == status, response.text
    output = capfd.readouterr()
    assert MARK not in caplog.text + output.out + output.err
    for path in filter(pathlib.Path.is_file, data_directory.rglob("*")):
        assert MARK.encode() not in path.read_bytes(), path
    if status != 200:
        assert MARK not in response.text


def test_keeps_no_answer_on_an_unexpected_error(
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Checks what is reported when the app itself fails."""

    async def fail(*_: object) -> bytes:
        raise RuntimeError("Broken on purpose")

    monkeypatch.setattr(checking.DocumentPrograms, "fill", fail)
    caplog.set_level(logging.DEBUG)

    response = _post(data_directory, _answers({"name:name": MARK}), None)

    assert response.status_code == 500
    output = capfd.readouterr()
    assert MARK not in caplog.text + output.out + output.err + response.text
