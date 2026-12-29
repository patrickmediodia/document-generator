"""Tests the database's operations, without knowing what database it is."""

from collections.abc import Callable, Iterator
from concurrent import futures
import datetime
import logging
import os
import pathlib
import threading
import traceback
import uuid

import bins
import postgres
import pytest
import sqlalchemy as sa
import stores

from app import api_models
from app import errors
from app.library.database import bin_operations
from app.library.database import operations
from app.library.database import tables
from app.library.database.sqlite import adapter as sqlite_adapter

# Where CI's Postgres is, as SQLAlchemy takes it.
_POSTGRES = "DOCGEN_TEST_POSTGRES_URL"
_UNKNOWN = uuid.UUID("00000000-0000-4000-8000-000000000000")

# The database that a test is about: a call gives the operations on the one
# library of the test, anew each time.
type _Library = Callable[[], operations.Database]


@pytest.fixture(name="library", params=["sqlite", "postgres"])
def _library_of(
    request: pytest.FixtureRequest, data_directory: pathlib.Path
) -> Iterator[_Library]:
    data_directory.mkdir()
    if request.param == "sqlite":
        yield lambda: sqlite_adapter.database(data_directory)
        return
    url = os.environ.get(_POSTGRES)
    if not url:
        # A skipped test would look like a pass, so CI must have it.
        if os.environ.get("CI"):
            pytest.fail(f"CI must set {_POSTGRES}")
        pytest.skip(f"Set {_POSTGRES} to test on Postgres")
    with postgres.own_schema(url) as schema:
        yield lambda: operations.Database(postgres.Adapter(url, schema))


def _open(library: _Library) -> operations.Database:
    database = library()
    database.prepare()
    return database


@pytest.fixture(name="database")
def _database(library: _Library) -> operations.Database:
    return _open(library)


def _add_in(
    change: operations.Change, template: api_models.Template, size: int = 4
) -> None:
    change.announce(size)
    change.add(template)


def _add(
    database: operations.Database, content: bytes, day: int = 1
) -> api_models.Template:
    template = stores.template(
        content,
        name=f"Day {day}",
        uploaded_at=datetime.datetime(2026, 1, day, tzinfo=datetime.UTC),
    )
    with database.change(template.sha256) as change:
        _add_in(change, template, len(content))
    return template


def test_adds_and_lists_newest_first(database: operations.Database) -> None:
    """Checks that the order is by upload time, not by the order of adding."""
    newest = _add(database, b"newest", day=3)
    oldest = _add(database, b"oldest", day=1)
    middle = _add(database, b"middle", day=2)

    assert database.summaries() == [
        api_models.TemplateSummary(
            may_delete=True,
            uploaded_by=None,
            id=template.id,
            name=template.name,
            uploaded_at=template.uploaded_at,
            sha256=template.sha256,
            field_count=0,
        )
        for template in (newest, middle, oldest)
    ]


def test_reads_a_template_and_which_file_it_has(
    database: operations.Database,
) -> None:
    """Checks what was added."""
    template = _add(database, b"file")

    assert database.get(template.id) == template
    assert database.file_of(template.id) == (template.sha256, 4)
    with database.change(template.sha256) as change:
        assert change.is_announced()
        assert change.template_with_file() == template


def test_knows_nothing_of_an_unknown_id(database: operations.Database) -> None:
    """Checks the operations that take an ID or a fingerprint."""
    assert database.get(_UNKNOWN) is None
    assert database.file_of(_UNKNOWN) is None
    with database.change(stores.template(b"file").sha256) as change:
        assert not change.is_announced()
        assert change.template_with_file() is None
        assert not change.forget_file()
    in_the_bin = bin_operations.Bin(database)
    assert not in_the_bin.move(_UNKNOWN, bins.START)
    assert in_the_bin.restore(_UNKNOWN) is None
    assert in_the_bin.remove(_UNKNOWN) is None


def test_forgets_the_file_of_a_removed_template(
    database: operations.Database,
) -> None:
    """Checks that the same file can then be added again."""
    template = _add(database, b"file")

    in_the_bin = bin_operations.Bin(database)
    assert in_the_bin.move(template.id, bins.START)
    assert in_the_bin.remove(template.id) == [template.sha256]
    with database.change(template.sha256) as change:
        assert change.forget_file()

    assert database.get(template.id) is None
    assert not database.summaries()
    assert not database.unused_files()
    _add(database, b"file")


def test_a_change_is_saved_whole_or_not_at_all(
    database: operations.Database,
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


def test_a_used_file_cannot_be_forgotten(database: operations.Database) -> None:
    """Checks that the database refuses, and the template stays."""
    template = _add(database, b"file")

    with database.change(template.sha256) as change:
        assert not change.forget_file()

    assert database.file_of(template.id) == (template.sha256, 4)


def test_two_changes_of_one_file_wait_for_each_other(
    database: operations.Database,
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


def test_lists_files_that_nothing_uses(database: operations.Database) -> None:
    """Checks a row that no template uses, beside one that a template does."""
    _add(database, b"used")
    unused = stores.template(b"unused").sha256
    with database.change(unused) as change:
        change.announce(6)

    assert database.unused_files() == [unused]


def test_adds_up_the_sizes(database: operations.Database) -> None:
    """Counts every file that may be on the disk, used or not."""
    unused = stores.template(b"unused").sha256
    with database.change(unused) as change:
        assert change.total_size() == 0
        change.announce(6)
    _add(database, b"used")

    with database.change(unused) as change:
        assert change.total_size() == 10


def test_looks_without_creating_anything(
    library: _Library, data_directory: pathlib.Path
) -> None:
    """Checks a missing database, a new one and one with a template."""
    with library().look() as contents:
        assert contents == (True, False)
    assert not list(data_directory.iterdir())

    database = _open(library)
    with database.look() as contents:
        assert contents == (False, False)

    _add(database, b"file")
    with database.look() as contents:
        assert contents == (False, True)


def test_keeps_templates_when_prepared_again(
    database: operations.Database, library: _Library
) -> None:
    """Checks a second start."""
    template = _add(database, b"file")

    again = _open(library)

    assert again.get(template.id) == template


def _change(database: operations.Database) -> None:
    with database.change(stores.template(b"file").sha256) as change:
        change.is_announced()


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
    library: _Library,
    operation: Callable[[operations.Database], object],
) -> None:
    """Checks a library that is not there."""
    with pytest.raises(errors.StorageError):
        operation(library())


def test_knows_which_names_are_taken(database: operations.Database) -> None:
    """Checks that a name is compared as names are."""
    _add(database, b"file", day=1)

    with database.change(stores.template(b"other").sha256) as change:
        assert change.has_name("  DAY  1 ")
        assert not change.has_name("Day 2")


def test_saves_what_a_new_connection_reads(
    database: operations.Database, library: _Library
) -> None:
    """Checks each kind of change against a database opened anew."""
    template = _add(database, b"file")
    assert library().get(template.id) == template

    in_the_bin = bin_operations.Bin(database)
    in_the_bin.move(template.id, bins.START)
    assert library().get(template.id) == (None,)
    in_the_bin.restore(template.id)
    assert library().get(template.id) == template
    in_the_bin.move(template.id, bins.START)
    in_the_bin.remove(template.id)

    assert library().get(template.id) is None


def test_two_writers_of_one_library_wait_for_each_other(
    database: operations.Database, library: _Library
) -> None:
    """Checks writers that share no lock but the database's own."""
    sha256 = stores.template(b"file").sha256
    other = library()
    entered = threading.Event()

    def second() -> bool:
        with other.change(sha256) as change:
            entered.set()
            return change.is_announced()

    with futures.ThreadPoolExecutor(1) as pool:
        with database.change(sha256) as change:
            waiting = pool.submit(second)
            assert not entered.wait(0.3)
            change.announce(4)

        assert waiting.result()


def test_lists_what_is_in_the_recycle_bin(
    database: operations.Database,
) -> None:
    """Checks the order, the sizes and the days of the entries."""
    first = _add(database, b"first", day=1)
    second = _add(database, b"second file", day=2)
    in_the_bin = bin_operations.Bin(database)
    in_the_bin.move(first.id, bins.START)
    in_the_bin.move(second.id, bins.START + datetime.timedelta(hours=1))

    entries = in_the_bin.entries(lambda days: 30 - days)

    assert [(each.id, each.size, each.days_left) for each in entries] == [
        (second.id, 11, 30),
        (first.id, 5, 30),
    ]
    assert not database.summaries()


def test_a_restored_template_gets_a_number_if_its_name_is_taken(
    database: operations.Database,
) -> None:
    """Checks a name that was taken while the template was in the bin."""
    first = _add(database, b"first", day=1)
    in_the_bin = bin_operations.Bin(database)
    in_the_bin.move(first.id, bins.START)
    _add(database, b"second", day=1)

    restored = in_the_bin.restore(first.id)

    assert restored is not None
    assert restored.name == "Day 1 (2)"
    assert library_names(database) == {"Day 1", "Day 1 (2)"}


def library_names(database: operations.Database) -> set[str]:
    """Reads the names in the gallery.

    Returns:
        The names.
    """
    return {summary.name for summary in database.summaries()}


def test_counts_each_date_once_and_removes_after_the_last(
    database: operations.Database,
) -> None:
    """Checks the count of days."""
    template = _add(database, b"file")
    in_the_bin = bin_operations.Bin(database)
    in_the_bin.move(template.id, bins.START)
    tomorrow = (bins.START + datetime.timedelta(days=1)).date()

    assert in_the_bin.count_day(lambda: tomorrow, 1) == 0
    assert in_the_bin.count_day(lambda: tomorrow, 1) == 0
    later = tomorrow + datetime.timedelta(days=1)
    assert in_the_bin.count_day(lambda: later, 1) == 1
    assert database.get(template.id) is None


@pytest.mark.parametrize("name", ["", "A" * 64, "../" * 21 + "x"])
def test_refuses_a_name_that_is_not_a_fingerprint(
    database: operations.Database, name: str
) -> None:
    """Checks that no other name can become a file's name."""
    with (
        pytest.raises(errors.StorageError),
        database.change(name) as change,
    ):
        change.announce(1)


@pytest.mark.parametrize(
    "change",
    [
        sa.delete(tables.Version),
        sa.update(tables.Template).values(current_version=2),
        sa.delete(tables.File),
        sa.update(tables.Template).values(deleted_at="then"),
    ],
    ids=["no version", "other version", "no file", "half deleted"],
)
def test_the_database_keeps_a_template_whole(
    database: operations.Database, change: sa.Executable
) -> None:
    """Checks the references and the columns about deleting."""
    template = _add(database, b"file")

    with pytest.raises(errors.StorageError), database.writing() as session:
        session.execute(change)

    assert database.get(template.id) == template
    assert database.file_of(template.id) == (template.sha256, 4)


def test_only_one_template_in_the_gallery_has_a_name(
    database: operations.Database,
) -> None:
    """Checks that the recycle bin holds no name."""
    first = _add(database, b"first", day=1)
    _add(database, b"second", day=2)
    rename = (
        sa.update(tables.Template)
        .where(tables.Template.name == "Day 2")
        .values(name_key="day 1")
    )

    with pytest.raises(errors.StorageError), database.writing() as session:
        session.execute(rename)

    bin_operations.Bin(database).move(first.id, bins.START)
    with database.writing() as session:
        session.execute(rename)


def test_an_error_names_no_template(database: operations.Database) -> None:
    """Checks the error and its causes, for a template that is added twice."""
    template = stores.template(b"file", name="Marker4711")
    with database.change(template.sha256) as change:
        _add_in(change, template)

    with (
        pytest.raises(errors.StorageError) as failure,
        database.change(template.sha256) as change,
    ):
        change.add(template)

    printed = "".join(traceback.format_exception(failure.value))
    assert "arker4711" not in printed


def test_a_printed_row_shows_nothing_that_it_holds() -> None:
    """Checks each class."""
    for row in (
        tables.File(sha256="Marker4711", size=4711),
        tables.Template(
            id="Marker4711",
            name="Marker4711",
            name_key="Marker4711",
            updated_at="Marker4711",
            current_version=4711,
        ),
        tables.Version(
            template_id="Marker4711",
            number=4711,
            uploaded_at="Marker4711",
            fields="Marker4711",
            notices="Marker4711",
            sha256="Marker4711",
        ),
    ):
        assert "4711" not in f"{row!r} {row}".partition(" at 0x")[0]


def test_the_recycle_bin_says_which_row_it_cannot_read(
    database: operations.Database, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks a row number, or the ID where rows have no number."""
    caplog.set_level(logging.WARNING)
    template = _add(database, b"file")
    in_the_bin = bin_operations.Bin(database)
    in_the_bin.move(template.id, bins.START)
    with database.writing() as session:
        session.execute(
            sa.update(tables.Template).values(deleted_at="Marker4711")
        )

    assert not in_the_bin.entries(lambda days: days)

    assert "in row 1," in caplog.text or str(template.id) in caplog.text
    assert "Marker4711" not in caplog.text


def test_a_row_that_cannot_be_read_is_left_out(
    database: operations.Database, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks that the log names it by its ID alone."""
    caplog.set_level(logging.WARNING)
    template = _add(database, b"file")
    with database.writing() as session:
        session.execute(sa.update(tables.Version).values(fields="Marker4711"))

    assert not database.summaries()

    assert str(template.id) in caplog.text
    assert "Marker4711" not in caplog.text
