"""Measures the app in its containers: 50 people, its memory and its starts.

It works on a Compose project of its own, `documents-generator-speed` on port
18600, and removes its containers, images and data at the end. Set
DOCGEN_TEST_PROJECT or DOCGEN_TEST_PORT to use others.
"""

import asyncio
import base64
import contextlib
import os
import pathlib
import tempfile
import time

from container_checks import api
from container_checks import failures
from container_checks import stack
import memory
import people
import word_files

_FOLDER = pathlib.Path(__file__).resolve().parent
_TEMPLATES = 1_000
_UNUSED_FILES = 1_000
_LONGEST_START_SECONDS = 300
_SERVICES = ("app", *(f"converter-{number}" for number in range(1, 5)))


def _fill_library(app: stack.Stack, templates: int, unused: int) -> None:
    """Adds templates and unused files while the app is stopped."""
    program = (_FOLDER / "fill_library.py").read_text()
    file = base64.b64encode(word_files.ordinary(20, 5)).decode()
    counts = (str(templates), str(unused))
    command = ("run", "--rm", "--no-deps", "-T", "--pull", "never", "app")
    app.compose(*command, "python", "-c", program, *counts, stdin=file)


def _time_start(app: stack.Stack, title: str) -> None:
    """Starts the stopped app and waits until it answers.

    Raises:
        failures.CheckError: It does not answer in time.
    """
    started = time.monotonic()
    app.compose("start", "app")
    while time.monotonic() - started < _LONGEST_START_SECONDS:
        with contextlib.suppress(OSError):
            if api.request(app.port, "GET", "/api/health")[0] == 200:
                break
        time.sleep(0.05)
    else:
        raise failures.CheckError(f"No answer in {_LONGEST_START_SECONDS} s")
    print(f"  {title:<45} {time.monotonic() - started:6.2f} s", flush=True)


def _measure(app: stack.Stack) -> None:
    app.start()
    app.compose("stop", "app")
    _fill_library(app, _TEMPLATES, 0)
    print("\nTime from starting the container to the first answer")
    _time_start(app, f"{_TEMPLATES:,} templates")
    with memory.Watch(app, _SERVICES):
        asyncio.run(people.measure(f"http://{api.HOST}:{app.port}"))
    app.compose("stop", "app")
    _fill_library(app, 0, _UNUSED_FILES)
    print("\nTime from starting the container to the first answer")
    _time_start(app, f"and {_UNUSED_FILES:,} files to clear up")


def main() -> None:
    """Measures one test project, and removes it."""
    with tempfile.TemporaryDirectory(prefix="docgen-speed-") as scratch:
        app = stack.Stack(
            project=os.environ.get("DOCGEN_TEST_PROJECT")
            or "documents-generator-speed",
            port=int(os.environ.get("DOCGEN_TEST_PORT") or "18600"),
            source=_FOLDER.parents[1],
            scratch=pathlib.Path(scratch),
        )
        app.require_unused()
        try:
            _measure(app)
        finally:
            app.remove()


if __name__ == "__main__":
    main()
