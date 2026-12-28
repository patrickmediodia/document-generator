"""Stops or fails each change at each statement, and requires it to be whole.

A change is saved wholly or not at all, whether the process is killed, a
statement or the saving fails, or the disk has no room.
"""

from collections.abc import Callable
import os
import pathlib
import signal
import subprocess
import sys

import killed
import pytest
import statements
import stores

from app import errors

_BACKEND = pathlib.Path(__file__).resolve().parents[2]
_CHANGES = ("start", "add", "bin", "restore", "delete", "expire")
# Each template's name, whether it is in the gallery, and its counted days.
type _State = list[tuple[object, ...]]


def _prepare(directory: pathlib.Path, action: str) -> None:
    """Makes the library that one change is made to."""
    if action == "start":
        return
    store = stores.store(directory)
    store.prepare()
    content = b"kept" * 1000
    store.add(stores.template(content, "Kept"), content)
    if action in ("restore", "delete", "expire"):
        killed.change(store, "bin")
    if action == "expire":
        # It has had all its days but the one that the change counts.
        stores.query(directory, "UPDATE templates SET bin_days = 30")


def _state(directory: pathlib.Path) -> _State:
    if not (directory / "templates.sqlite3").exists():
        return []
    # A killed first start may leave a database without tables.
    if not stores.query(directory, "SELECT name FROM sqlite_master"):
        return []
    return stores.query(
        directory,
        "SELECT name, deleted_at IS NULL, bin_days FROM templates"
        " ORDER BY name",
    )


def _expected(directory: pathlib.Path, action: str) -> tuple[_State, _State]:
    """Makes the change once, undisturbed.

    Returns:
        The state before and after it.
    """
    _prepare(directory, action)
    before = _state(directory)
    store = stores.store(directory)
    if action != "start":
        store.prepare()
    killed.change(store, action)
    return before, _state(directory)


def _require_whole(
    directory: pathlib.Path, expected: tuple[_State, _State]
) -> None:
    """Requires the old state or the new one, and that a start finishes."""
    # Reading it lets SQLite undo what was not saved.
    assert _state(directory) in expected
    stores.store(directory).prepare()
    assert _state(directory) in expected
    assert not stores.templates_without_their_file(directory)
    assert not stores.leftovers(directory)
    assert not stores.query(
        directory,
        "SELECT id FROM templates WHERE NOT EXISTS (SELECT 1 FROM versions"
        " WHERE template_id = templates.id AND number = current_version)",
    )


@pytest.mark.parametrize("journal", ["", "spilled "])
@pytest.mark.parametrize("action", _CHANGES)
def test_a_kill_before_any_statement_leaves_a_whole_library(
    disk_directory: pathlib.Path, action: str, journal: str
) -> None:
    """Kills the change before each statement, until it is not killed."""
    expected = _expected(disk_directory / "undisturbed", action)
    step = 0
    while True:
        step += 1
        directory = disk_directory / str(step)
        _prepare(directory, action)
        code = subprocess.run(
            [
                sys.executable,
                "tests/helpers/library/killed.py",
                str(directory),
                action,
                f"{journal}{step}",
            ],
            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
            cwd=_BACKEND,
            check=False,
        ).returncode
        _require_whole(directory, expected)
        if code == 0:
            break
        assert code == -signal.SIGKILL
    assert step > 5


def _failing_at(step: int) -> Callable[[object, str], None]:
    count: list[None] = []

    def before(connection: object, sql: str) -> None:
        del connection, sql
        count.append(None)
        if len(count) == step:
            raise stores.disk_failure()

    return before


@pytest.mark.parametrize("action", _CHANGES)
def test_a_failing_statement_changes_nothing_or_all(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    """Fails each statement in turn, and each saving."""
    expected = _expected(tmp_path / "undisturbed", action)
    step = 0
    while True:
        step += 1
        directory = tmp_path / str(step)
        _prepare(directory, action)
        store = stores.store(directory)
        if action != "start":
            store.prepare()
        failed = False
        with monkeypatch.context() as patch:
            statements.before_each(patch, _failing_at(step))
            try:
                killed.change(store, action)
            except errors.StartError, errors.StorageError:
                failed = True
        _require_whole(directory, expected)
        # A failure that is only logged, as of a clean-up, ends the loop too
        # once every statement had its turn.
        if not failed and _state(directory) == expected[1]:
            break
    assert step > 1


def test_no_room_adds_a_template_whole_or_not_at_all(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lets the database grow by one page more each time, until it adds."""
    store = stores.store(data_directory)
    store.prepare()
    pages = stores.query(data_directory, "PRAGMA page_count")[0][0]
    assert isinstance(pages, int)
    # A template that needs several new pages.
    name = "Long name " * 2000
    refused = 0
    while True:
        with monkeypatch.context() as patch:
            stores.limit_pages(patch, pages + refused)
            try:
                store.add(
                    stores.template(killed.CONTENT, name[:255]),
                    killed.CONTENT,
                )
                break
            except errors.DiskFullError:
                pass
        assert not _state(data_directory)
        assert not stores.templates_without_their_file(data_directory)
        refused += 1
        assert refused < 100

    assert _state(data_directory) == [(name[:255], 1, None)]
