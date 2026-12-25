"""Tests the database's operations, without knowing what database it is."""

from collections.abc import Callable
import datetime
import pathlib
import uuid

import pytest
import stores

from app import api_models
from app import errors
from app.database import sqlite

_UNKNOWN = uuid.UUID("00000000-0000-4000-8000-000000000000")


@pytest.fixture(name="database")
def _database(data_directory: pathlib.Path) -> sqlite.Database:
    database = sqlite.Database(data_directory)
    database.prepare()
    return database


def _add(
    database: sqlite.Database, content: bytes, day: int = 1
) -> api_models.Template:
    template = stores.template(
        content,
        name=f"Day {day}",
        uploaded_at=datetime.datetime(2026, 1, day, tzinfo=datetime.UTC),
    )
    assert database.add(template, content) is None
    return template


def test_adds_and_lists_newest_first(database: sqlite.Database) -> None:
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


def test_reads_a_template_and_its_file(database: sqlite.Database) -> None:
    """Checks what was added."""
    template = _add(database, b"file")

    assert database.get(template.id) == template
    assert database.content(template.id) == b"file"


def test_does_not_add_a_file_that_is_there(database: sqlite.Database) -> None:
    """Checks that the answer is the template that holds the file."""
    first = _add(database, b"file")

    assert database.add(stores.template(b"file"), b"file") == first
    assert [summary.id for summary in database.summaries()] == [first.id]


def test_knows_nothing_of_an_unknown_id(database: sqlite.Database) -> None:
    """Checks the three operations that take an ID."""
    assert database.get(_UNKNOWN) is None
    assert database.content(_UNKNOWN) is None
    assert not database.delete(_UNKNOWN)


def test_deletes_a_template_and_its_file(database: sqlite.Database) -> None:
    """Checks that the same file can then be added again."""
    template = _add(database, b"file")

    assert database.delete(template.id)

    assert database.get(template.id) is None
    assert database.content(template.id) is None
    assert not database.summaries()
    _add(database, b"file")


def test_keeps_templates_when_prepared_again(
    database: sqlite.Database, data_directory: pathlib.Path
) -> None:
    """Checks a second start."""
    template = _add(database, b"file")

    again = sqlite.Database(data_directory)
    again.prepare()

    assert again.get(template.id) == template


@pytest.mark.parametrize(
    "operation",
    [
        lambda database: database.summaries(),
        lambda database: database.get(_UNKNOWN),
        lambda database: database.content(_UNKNOWN),
        lambda database: database.delete(_UNKNOWN),
        lambda database: database.add(stores.template(b"file"), b"file"),
    ],
    ids=["summaries", "get", "content", "delete", "add"],
)
def test_a_failure_is_the_apps_own_error(
    data_directory: pathlib.Path,
    operation: Callable[[sqlite.Database], object],
) -> None:
    """Checks a library that is not there."""
    with pytest.raises(errors.StorageError):
        operation(sqlite.Database(data_directory))


def test_a_failed_start_is_the_apps_own_error(
    data_directory: pathlib.Path,
) -> None:
    """Checks a data directory that is a file."""
    data_directory.write_text("not a directory", encoding="utf-8")

    with pytest.raises(errors.StorageError):
        sqlite.Database(data_directory).prepare()
