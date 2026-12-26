"""Tests the library when processes are killed, or several run at once.

The data directory is on a real disk, where flushing and locking do their work.
"""

import os
import pathlib
import signal
import subprocess
import sys
import time

import bins
import churn
import killed
import pytest
import stores

_BACKEND = pathlib.Path(__file__).resolve().parents[2]
_KEPT = b"kept" * 1000


def _command(script: str, *arguments: str) -> list[str]:
    return [
        sys.executable,
        str(_BACKEND / "tests/helpers/library" / script),
        *arguments,
    ]


def _environment() -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}


def _kill(directory: pathlib.Path, action: str, step: str) -> None:
    ended = subprocess.run(
        _command("killed.py", str(directory), action, step),
        env=_environment(),
        check=False,
    )
    assert ended.returncode == -signal.SIGKILL
    journal = directory / "templates.sqlite3-journal"
    assert journal.exists() or not step.startswith("while SQLite")


def _start_and_check(directory: pathlib.Path) -> None:
    """Starts after a kill, before anything else has opened the database."""
    store = stores.store(directory)
    store.prepare()

    assert not stores.templates_without_their_file(directory)
    assert not stores.leftovers(directory)
    store.add(stores.template(killed.CONTENT), killed.CONTENT)
    assert not stores.templates_without_their_file(directory)


def _library(directory: pathlib.Path) -> None:
    store = stores.store(directory)
    store.prepare()
    store.add(stores.template(_KEPT), _KEPT)


def _kept_is_there(directory: pathlib.Path) -> bool:
    path = stores.file_path(directory, stores.template(_KEPT).sha256)
    return path.read_bytes() == _KEPT


@pytest.mark.parametrize("step", killed.ADDING)
def test_kill_while_adding(disk_directory: pathlib.Path, step: str) -> None:
    """Checks every step of adding, and while SQLite saves."""
    _library(disk_directory)

    _kill(disk_directory, "add", step)

    _start_and_check(disk_directory)
    assert _kept_is_there(disk_directory)


def _doomed(directory: pathlib.Path) -> None:
    """Adds a template and deletes it to the recycle bin, 31 days ago."""
    _library(directory)
    store = stores.store(directory)
    template = store.add(
        stores.template(killed.CONTENT, "Doomed"), killed.CONTENT
    )
    clock = bins.Clock()
    bins.of(store, clock).move(template.id)
    count = bins.day_count(directory, clock)
    for _ in range(30):
        clock.pass_days(1)
        count.run()


@pytest.mark.parametrize(
    ("action", "step"),
    [("delete", step) for step in killed.DELETING]
    + [("expire", step) for step in killed.EXPIRING],
)
def test_kill_while_removing(
    disk_directory: pathlib.Path, action: str, step: str
) -> None:
    """Checks each step of removing: by a person, and after 30 days."""
    _doomed(disk_directory)

    _kill(disk_directory, action, step)

    entries = bins.of(stores.store(disk_directory)).entries()
    unsaved = step in (
        "before saving the removal",
        "while SQLite saves the removal",
    )
    assert [entry.name for entry in entries] == (["Doomed"] if unsaved else [])
    _start_and_check(disk_directory)
    assert _kept_is_there(disk_directory)


@pytest.mark.parametrize("step", killed.STARTING)
def test_kill_at_each_step_of_the_first_start(
    disk_directory: pathlib.Path, step: str
) -> None:
    """Checks that the next start continues."""
    _kill(disk_directory, "start", step)

    _start_and_check(disk_directory)
    assert len(list((disk_directory / "files").iterdir())) == 256


def test_several_processes_and_threads_at_once(
    disk_directory: pathlib.Path, pytestconfig: pytest.Config
) -> None:
    """Adds and deletes the same files while other copies start.

    The processes begin with no library, so their first starts meet too.
    """
    command = _command(
        "churn.py",
        str(disk_directory),
        str(pytestconfig.getoption("race_seconds")),
    )
    running = [
        subprocess.Popen(
            command,
            env=_environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(3)
    ]
    try:
        while any(process.poll() is None for process in running):
            churn.start(stores.store(disk_directory))
            time.sleep(0.05)
    finally:
        ended = [process.communicate(timeout=60) for process in running]

    assert [process.returncode for process in running] == [0, 0, 0], ended
    assert sum(int(output) for output, _ in ended) > 0, ended
    _start_and_check(disk_directory)
