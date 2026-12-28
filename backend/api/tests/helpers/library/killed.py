"""Does one thing to a library, and is killed at a named step of it.

Run as `killed.py DIRECTORY ACTION STEP`. The kill is that of `kill -9`.
"""

import os
import pathlib
import shutil
import signal
import sys
import typing

import bins
import pytest
import statements
import stores

from app.backup import __main__ as command_line
from app.backup import folder as backup_folder
from app.library import bin_days
from app.library import file_cleanup
from app.library import file_folder
from app.library import recycle_bin
from app.library import restore_marker
from app.library import template_store
from app.library.database import bin_operations
from app.library.database import operations
from app.library.database.sqlite import connection as sqlite_connection
from app.library.database.sqlite import inspection
from app.library.database.sqlite import table_format

# What the process adds or deletes.
CONTENT = b"new" * 1000


class Kill(typing.NamedTuple):
    """Where a process is killed: at one call of one function.

    Attributes:
        owner: What has the function.
        name: The function's name.
        after: Whether it is killed when the call returns, not before it.
        call: Which call, counted from 1.
        leaving: What the kill leaves half done: "file" or "database".
    """

    owner: object
    name: str
    after: bool = False
    call: int = 1
    leaving: str = ""


_Change = operations.Change
_Files = file_folder.FileFolder
_Store = template_store.TemplateStore

ADDING = {
    "before saving the file's row": Kill(_Change, "announce", after=True),
    "after saving the file's row": Kill(_Change, "is_announced"),
    "half written": Kill(os, "fsync", leaving="file"),
    "written": Kill(os, "fsync"),
    "flushed": Kill(pathlib.Path, "replace"),
    "renamed": Kill(_Files, "flush_folder"),
    "folder flushed": Kill(_Files, "flush_folder", after=True),
    "template added": Kill(_Change, "add", after=True),
    "saved": Kill(_Store, "add", after=True),
    "while SQLite saves the file's row": Kill(
        _Change, "announce", after=True, leaving="database"
    ),
    "while SQLite saves the template": Kill(
        _Change, "add", after=True, leaving="database"
    ),
}
# The first statement of this name is the one that saves the removal.
_COMMIT = "COMMIT"
_REMOVING = {
    "before saving the removal": Kill(None, _COMMIT),
    "after saving the removal": Kill(_Change, "forget_file"),
    "file removed": Kill(_Files, "flush_folder"),
    "folder flushed": Kill(_Files, "flush_folder", after=True),
    "while SQLite saves the removal": Kill(None, _COMMIT, leaving="database"),
    "while SQLite saves the clean-up": Kill(
        _Files, "flush_folder", after=True, leaving="database"
    ),
}
# Deleting for good, and the removal of what has had its days.
DELETING = _REMOVING | {
    "saved": Kill(recycle_bin.RecycleBin, "delete_for_good", after=True),
}
EXPIRING = _REMOVING | {
    "before the clean-up": Kill(file_cleanup.FileCleanup, "remove_all"),
    "saved": Kill(bin_days.DayCount, "run", after=True),
}
STARTING = {
    "files folder made": Kill(pathlib.Path, "mkdir", after=True, call=2),
    "some folders made": Kill(pathlib.Path, "mkdir", after=True, call=12),
    "folders made": Kill(operations.Database, "prepare"),
    "empty database": Kill(table_format, "create"),
    "tables created": Kill(table_format, "create", after=True),
    "saved": Kill(operations.Database, "prepare", after=True),
    "while SQLite saves the tables": Kill(
        table_format, "create", after=True, leaving="database"
    ),
}


SAVING = {
    "a file copied": Kill(_Files, "write", after=True),
    "files copied": Kill(sqlite_connection, "copy_database"),
    "database copied aside": Kill(
        sqlite_connection, "copy_database", after=True
    ),
    "copy not yet named": Kill(shutil, "copyfileobj", after=True),
    "saved": Kill(backup_folder.BackupFolder, "add", after=True),
}
RESTORING = {
    "new database written": Kill(shutil, "copyfileobj", after=True),
    "marker written": Kill(restore_marker, "write", after=True),
    "a file put back": Kill(_Files, "write", after=True),
    "files put back": Kill(inspection, "settle"),
    "old database settled": Kill(inspection, "settle", after=True),
    "database not yet swapped": Kill(file_folder, "put_in_place"),
    "database swapped": Kill(_Files, "remove_others"),
    "marker not yet removed": Kill(restore_marker, "remove"),
    "restored": Kill(restore_marker, "remove", after=True),
}


def _tear(directory: pathlib.Path) -> None:
    """Is killed while SQLite saves a change to the templates themselves."""
    connection = stores.open_database(directory)
    stores.change_without_saving(connection)
    os.kill(os.getpid(), signal.SIGKILL)


def _die(kill: Kill, args: tuple[object, ...]) -> None:
    if kill.leaving == "file":
        # The function is fsync, so the file is written and open.
        descriptor = args[0]
        assert isinstance(descriptor, int)
        os.ftruncate(descriptor, len(CONTENT) // 2)
    os.kill(os.getpid(), signal.SIGKILL)


def _arm(patch: pytest.MonkeyPatch, kill: Kill) -> None:
    if kill.name == _COMMIT:
        stores.kill_when_saving(patch, journal=kill.leaving == "database")
        return
    connections = stores.record_connections(patch)
    real = getattr(kill.owner, kill.name)
    calls: list[None] = []

    def killing(*args: object, **kwargs: object) -> object:
        calls.append(None)
        if len(calls) != kill.call:
            return real(*args, **kwargs)
        result = real(*args, **kwargs) if kill.after else None
        if kill.leaving == "database":
            stores.leave_a_journal(connections[-1])
        _die(kill, args)
        return result

    patch.setattr(kill.owner, kill.name, killing)


def _arm_statement(patch: pytest.MonkeyPatch, step: str) -> None:
    """Is killed before a statement, counted from now on.

    Args:
        patch: Arms the kill.
        step: The number of the statement. A leading "spilled " lets SQLite
            write into the database file before a change is saved, so that a
            journal is left.
    """
    spilled = step.startswith("spilled ")
    number = int(step.removeprefix("spilled "))
    count: list[None] = []

    def before(connection: object, sql: str) -> None:
        del sql
        count.append(None)
        if len(count) == number:
            os.kill(os.getpid(), signal.SIGKILL)
        if spilled:
            stores.use_a_small_cache(connection)

    statements.before_each(patch, before)


def change(store: template_store.TemplateStore, action: str) -> None:
    """Makes one of the changes that people make, or a start.

    Args:
        store: The library, started unless the action is "start".
        action: "start", "add", "bin", "restore", "delete" or "expire".
    """
    if action == "start":
        store.prepare()
    elif action == "add":
        store.add(stores.template(CONTENT, "Added"), CONTENT)
    elif action == "expire":
        clock = bins.Clock()
        clock.pass_days(31)
        bin_days.DayCount(
            bin_operations.Bin(store.database), store.cleanup, clock
        ).run()
    elif action == "bin":
        bins.of(store).move(store.summaries()[0].id)
    else:
        in_the_bin = bins.of(store)
        identifier = in_the_bin.entries()[0].id
        if action == "restore":
            in_the_bin.restore(identifier)
        else:
            in_the_bin.delete_for_good(identifier)


def _copy(*, newest: bool) -> str:
    copies = pathlib.Path(os.environ["DOCGEN_BACKUP_DIR"], "copies")
    names = sorted(path.stem for path in copies.glob("*.sqlite3"))
    return names[-1 if newest else 0]


def _remove(
    patch: pytest.MonkeyPatch,
    directory: pathlib.Path,
    action: str,
    step: str,
) -> None:
    """Is killed while the template in the recycle bin is removed."""
    store = stores.store(directory)
    if action == "delete":
        doomed = bins.of(store)
        identifier = doomed.entries()[0].id
        _arm(patch, DELETING[step])
        doomed.delete_for_good(identifier)
    else:
        # The library's days are counted already, so this is the last one.
        clock = bins.Clock()
        clock.pass_days(31)
        _arm(patch, EXPIRING[step])
        bins.day_count(directory, clock).run()


def main() -> None:
    """Runs the action that the command line names."""
    directory, action, step = sys.argv[1:]
    store = stores.store(pathlib.Path(directory))
    patch = pytest.MonkeyPatch()
    if step.removeprefix("spilled ").isdigit():
        if action != "start":
            store.prepare()
        _arm_statement(patch, step)
        change(store, action)
        return
    if action == "save":
        _arm(patch, SAVING[step])
        command_line.main(["save"])
        return
    if action.startswith("restore"):
        _arm(patch, RESTORING[step])
        copy = _copy(newest=action == "restore newest")
        command_line.main(["restore", copy])
        return
    if action == "change":
        _tear(pathlib.Path(directory))
    if action == "start":
        _arm(patch, STARTING[step])
        store.prepare()
        return
    store.prepare()
    if action == "add":
        _arm(patch, ADDING[step])
        store.add(stores.template(CONTENT), CONTENT)
    else:
        _remove(patch, pathlib.Path(directory), action, step)


if __name__ == "__main__":
    main()
