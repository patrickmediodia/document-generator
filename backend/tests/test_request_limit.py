"""Tests how many connections the server takes, as people start it."""

from collections.abc import Callable, Iterator
import contextlib
import http.client
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import time
import uuid

from anyio import to_thread
import fastapi
from fastapi import testclient
import pytest

from app import work_queue

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_LIMIT_OPTION = "--limit-concurrency"
# 50 people, with the connections that a browser opens to one address.
_BROWSER_CONNECTIONS = 50 * 6


def _container_command() -> list[str]:
    dockerfile = (_ROOT / "Dockerfile").read_text()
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


def _wait_for_health(port: int, status: int) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        with contextlib.suppress(OSError):
            if _health(port)[0] == status:
                return
        time.sleep(0.05)
    pytest.fail(f"The health check never answered {status}.")


@pytest.fixture(name="port")
def _server(tmp_path: pathlib.Path) -> Iterator[int]:
    port = _free_port()
    options = _container_command()[1:]
    options[options.index("--host") + 1] = "127.0.0.1"
    options[options.index("--port") + 1] = str(port)
    with subprocess.Popen(
        [sys.executable, "-m", "uvicorn", *options],
        cwd=_ROOT / "backend",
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
        started = time.monotonic()
        answer = _health(port)

        assert answer == (503, "Service Unavailable")
        assert time.monotonic() - started < 1

    _wait_for_health(port, 200)


@pytest.mark.parametrize("name", ["README.md", "docs/development.md"])
def test_documented_commands_have_the_same_limit(name: str) -> None:
    """Checks the commands that people copy."""
    commands = re.findall(
        r"^.*uvicorn app\.main:app.*$", (_ROOT / name).read_text(), re.MULTILINE
    )

    assert commands
    for command in commands:
        assert f"{_LIMIT_OPTION} {_limit()}" in command


def test_a_filling_takes_its_place_before_it_waits_for_a_thread(
    client: testclient.TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that answers are not parsed and then left to pile up."""
    # A request that waits for a thread without a place holds its parsed
    # answers, and nothing but the connection limit bounds how many do.
    events: list[str] = []
    run_sync = to_thread.run_sync
    hold = work_queue.WorkQueue.hold

    async def recorded_thread[*Arguments](
        function: Callable[[*Arguments], object],
        *arguments: *Arguments,
        **options: object,
    ) -> object:
        del options
        events.append("thread")
        return await run_sync(function, *arguments)

    def recorded_place(
        queue: work_queue.WorkQueue, request: fastapi.Request
    ) -> contextlib.AbstractAsyncContextManager[None]:
        events.append("place")
        return hold(queue, request)

    monkeypatch.setattr(to_thread, "run_sync", recorded_thread)
    monkeypatch.setattr(work_queue.WorkQueue, "hold", recorded_place)

    client.post(
        f"/api/templates/{uuid.uuid4()}/documents", json={"answers": {}}
    )

    assert events[0] == "place"
