"""Tests the database's operations, without knowing what database it is."""

from collections.abc import Callable
from concurrent import futures
import datetime
import pathlib
import threading
import uuid

import bins
import pytest
import stores

from app import api_models
from app import errors
from app.library.database import sqlite
from app.library.database import sqlite_bin

# The database that these tests are about.
_Database = sqlite.Database

_UNKNOWN = uuid.UUID("00000000-0000-4000-8000-000000000000")


def _open(directory: pathlib.Path) -> _Database:
    database = _Database(directory)
    database.prepare()
    return database


@pytest.fixture(name="database")
def _database(data_directory: pathlib.Path) -> _Database:
    data_directory.mkdir()
    return _open(data_directory)


def _add_in(
    change: sqlite.Change, template: api_models.Template, size: int = 4
) -> None:
    change.announce(size)
    change.add(template)


def _add(
    database: _Database, content: bytes, day: int = 1
) -> api_models.Template:
    template = stores.template(
        content,
        name=f"Day {day}",
        uploaded_at=datetime.datetime(2026, 1, day, tzinfo=datetime.UTC),
    )
    with database.change(template.sha256) as change:
        _add_in(change, template, len(content))
    return template


def test_adds_and_lists_newest_first(database: _Database) -> None:
    """Checks that the order is by upload time, not by the order of adding."""
    newest = _add(database, b"newest", day=3)
    oldest = _add(database, b"oldest", day=1)
    middle = _add(database, b"middle", day=2)

    assert database.summaries() == [
        api_models.TemplateSummary(
            id=template.id,
            name=template.name,
            uploaded_at=template.uploaded_at,
            sha256=template.sha256,
            field_count=0,
        )
        for template in (newest, middle, oldest)
    ]


def test_reads_a_template_and_which_file_it_has(
    database: _Database,
) -> None:
    """Checks what was added."""
    template = _add(database, b"file")

    assert database.get(template.id) == template
    assert database.file_of(template.id) == (template.sha256, 4)
    with database.change(template.sha256) as change:
        assert change.is_announced()
        assert change.template_with_file() == template


def test_knows_nothing_of_an_unknown_id(database: _Database) -> None:
    """Checks the operations that take an ID or a fingerprint."""
    assert database.get(_UNKNOWN) is None
    assert database.file_of(_UNKNOWN) is None
    with database.change(stores.template(b"file").sha256) as change:
        assert not change.is_announced()
        assert change.template_with_file() is None
        assert not change.forget_file()
    in_the_bin = sqlite_bin.Bin(database)
    assert not in_the_bin.move(_UNKNOWN, bins.START)
    assert in_the_bin.restore(_UNKNOWN) is None
    assert in_the_bin.remove(_UNKNOWN) is None


def test_forgets_the_file_of_a_removed_template(
    database: _Database,
) -> None:
    """Checks that the same file can then be added again."""
    template = _add(database, b"file")

    in_the_bin = sqlite_bin.Bin(database)
    assert in_the_bin.move(template.id, bins.START)
    assert in_the_bin.remove(template.id) == [template.sha256]
    with database.change(template.sha256) as change:
        assert change.forget_file()

    assert database.get(template.id) is None
    assert not database.summaries()
    assert not database.unused_files()
    _add(database, b"file")


def test_a_change_is_saved_whole_or_not_at_all(
    database: _Database,
) -> None:
    """Checks a block that fails after it has written."""
    template = stores.template(b"file")

    def fail() -> None:
        with database.change(template.sha256) as change:
            _add_in(change, template)
            raise errors.StorageError("trouble")

    with pytest.raises(errors.StorageError, match="trouble"):
        fail()

    assert not database.summaries()
    assert not database.unused_files()


def test_a_used_file_cannot_be_forgotten(database: _Database) -> None:
    """Checks that the database refuses, and the template stays."""
    template = _add(database, b"file")

    with database.change(template.sha256) as change:
        assert not change.forget_file()

    assert database.file_of(template.id) == (template.sha256, 4)


def test_two_changes_of_one_file_wait_for_each_other(
    database: _Database,
) -> None:
    """Checks that nobody else changes the file meanwhile."""
    sha256 = stores.template(b"file").sha256
    entered = threading.Event()

    def other() -> bool:
        with database.change(sha256) as change:
            entered.set()
            return change.is_announced()

    with futures.ThreadPoolExecutor(1) as pool:
        with database.change(sha256) as change:
            waiting = pool.submit(other)
            assert not entered.wait(0.1)
            change.announce(4)

        assert waiting.result()


def test_lists_files_that_nothing_uses(database: _Database) -> None:
    """Checks a row that no template uses, beside one that a template does."""
    _add(database, b"used")
    unused = stores.template(b"unused").sha256
    with database.change(unused) as change:
        change.announce(6)

    assert database.unused_files() == [unused]


def test_adds_up_the_sizes(database: _Database) -> None:
    """Counts every file that may be on the disk, used or not."""
    unused = stores.template(b"unused").sha256
    with database.change(unused) as change:
        assert change.total_size() == 0
        change.announce(6)
    _add(database, b"used")

    with database.change(unused) as change:
        assert change.total_size() == 10


def test_looks_without_creating_anything(
    data_directory: pathlib.Path,
) -> None:
    """Checks a missing database, a new one and one with a template."""
    data_directory.mkdir()
    with _Database(data_directory).look() as contents:
        assert contents == (True, False)
    assert not list(data_directory.iterdir())

    database = _open(data_directory)
    with database.look() as contents:
        assert contents == (False, False)

    _add(database, b"file")
    with database.look() as contents:
        assert contents == (False, True)


def test_keeps_templates_when_prepared_again(
    database: _Database, data_directory: pathlib.Path
) -> None:
    """Checks a second start."""
    template = _add(database, b"file")

    again = _open(data_directory)

    assert again.get(template.id) == template


def _change(database: _Database) -> None:
    with database.change(stores.template(b"file").sha256):
        pass


@pytest.mark.parametrize(
    "operation",
    [
        lambda database: database.summaries(),
        lambda database: database.get(_UNKNOWN),
        lambda database: database.file_of(_UNKNOWN),
        lambda database: database.unused_files(),
        _change,
    ],
    ids=["summaries", "get", "file_of", "unused_files", "change"],
)
def test_a_failure_is_the_apps_own_error(
    data_directory: pathlib.Path,
    operation: Callable[[_Database], object],
) -> None:
    """Checks a library that is not there."""
    with pytest.raises(errors.StorageError):
        operation(_Database(data_directory))


def test_knows_which_names_are_taken(database: _Database) -> None:
    """Checks that a name is compared as names are."""
    _add(database, b"file", day=1)

    with database.change(stores.template(b"other").sha256) as change:
        assert change.has_name("  DAY  1 ")
        assert not change.has_name("Day 2")
