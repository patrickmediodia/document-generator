"""Tests how many connections the server takes, as people start it."""

from collections.abc import Iterator
import contextlib
import http.client
import json
import os
import pathlib
import re
import resource
import socket
import subprocess
import sys
import time
import uuid

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[4]
_LIMIT_OPTION = "--limit-concurrency"
# 50 people, with the connections that a browser opens to one address.
_BROWSER_CONNECTIONS = 50 * 6
# Files that the test and the server each open besides the held connections.
_OTHER_FILES = 100


def _container_command() -> list[str]:
    dockerfile = (_ROOT / "docker/app.Dockerfile").read_text()
    command: object = json.loads(
        dockerfile.rpartition("\nCMD ")[2].splitlines()[0]
    )
    assert isinstance(command, list)
    return [str(word) for word in command]


def _limit() -> int:
    command = _container_command()
    return int(command[command.index(_LIMIT_OPTION) + 1])


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _health(port: int) -> tuple[int, str]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", "/api/health")
        response = connection.getresponse()
        return response.status, response.read().decode()
    finally:
        connection.close()


def _wait_for_health(port: int, status: int) -> str:
    """Asks until the health check answers with a status.

    Returns:
        What it says then.
    """
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        with contextlib.suppress(OSError):
            answer = _health(port)
            if answer[0] == status:
                return answer[1]
        time.sleep(0.05)
    pytest.fail(f"The health check never answered {status}.")


@pytest.fixture(name="port")
def _server(tmp_path: pathlib.Path) -> Iterator[int]:
    needed = _limit() + _OTHER_FILES
    allowed = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    if allowed < needed:
        pytest.skip(
            f"Needs {needed} open files, and {allowed} are allowed. Run "
            "`ulimit -n 1024` first."
        )
    port = _free_port()
    options = _container_command()[1:]
    options[options.index("--host") + 1] = "127.0.0.1"
    options[options.index("--port") + 1] = str(port)
    with subprocess.Popen(
        [sys.executable, "-m", "uvicorn", *options],
        cwd=_ROOT / "backend/api",
        env={**os.environ, "DOCGEN_DATA_DIR": str(tmp_path / "data")},
    ) as server:
        try:
            _wait_for_health(port, 200)
            yield port
        finally:
            server.terminate()


@contextlib.contextmanager
def _unfinished_requests(port: int, count: int) -> Iterator[None]:
    """Holds connections whose answers for a document never finish."""
    start = (
        f"POST /api/templates/{uuid.uuid4()}/documents HTTP/1.1\r\n"
        "Host: localhost\r\nContent-Type: application/json\r\n"
        "Content-Length: 1000\r\n\r\n{"
    ).encode()
    with contextlib.ExitStack() as held:
        for _ in range(count):
            connection = held.enter_context(
                socket.create_connection(("127.0.0.1", port), timeout=5)
            )
            connection.sendall(start)
        yield


def test_every_browser_of_50_people_is_served(port: int) -> None:
    """Checks that the limit leaves room for them and the health check."""
    with _unfinished_requests(port, _BROWSER_CONNECTIONS):
        # One more, as the container's health check is.
        assert _health(port)[0] == 200


def test_a_request_over_the_limit_is_refused_until_others_end(
    port: int,
) -> None:
    """Checks the refusal and that serving resumes."""
    with _unfinished_requests(port, _limit()):
        # The server may still be taking in the connections.
        assert _wait_for_health(port, 503) == "Service Unavailable"

    _wait_for_health(port, 200)


def test_documented_commands_have_the_same_limit() -> None:
    """Checks the commands that people copy."""
    guide = (_ROOT / "docs/development/getting-started.md").read_text()
    commands = re.findall(r"^.*uvicorn app\.main:app.*$", guide, re.MULTILINE)

    assert commands
    for command in commands:
        assert f"{_LIMIT_OPTION} {_limit()}" in command
