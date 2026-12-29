"""Checks that the helpers that watch and fail statements still see them."""

import pathlib
import uuid

import bins
import pytest
import statements
import stores

from app import errors
from app.library.database import bin_operations
from app.library.database.sqlite import adapter as sqlite_adapter


def _library(directory: pathlib.Path) -> tuple[bin_operations.Bin, str]:
    directory.mkdir()
    database = sqlite_adapter.database(directory)
    database.prepare()
    template = stores.template(b"file")
    with database.change(template.sha256) as change:
        change.announce(4)
        change.add(template)
    return bin_operations.Bin(database), str(template.id)


def _deleted_at(directory: pathlib.Path) -> object:
    return stores.query(directory, "SELECT deleted_at FROM templates")[0][0]


def test_sees_each_statement_of_a_change_and_its_saving(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Watches a change that the ORM makes."""
    in_the_bin, identifier = _library(data_directory)
    ran: list[str] = []
    statements.before_each(monkeypatch, lambda _, sql: ran.append(sql))

    assert in_the_bin.move(uuid.UUID(identifier), bins.START)

    assert any(sql.startswith("UPDATE templates") for sql in ran), ran
    assert ran[-1] == "COMMIT"


def test_a_refused_save_saves_nothing(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fails the saving of a change that the ORM makes."""
    in_the_bin, identifier = _library(data_directory)
    stores.refuse_to_save(monkeypatch)

    with pytest.raises(errors.DiskFullError):
        in_the_bin.move(uuid.UUID(identifier), bins.START)

    assert _deleted_at(data_directory) is None


def test_an_added_template_is_sent_before_the_method_returns(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kills after `announce` and `add` rely on this."""
    data_directory.mkdir()
    database = sqlite_adapter.database(data_directory)
    database.prepare()
    template = stores.template(b"file")
    ran: list[str] = []
    statements.before_each(monkeypatch, lambda _, sql: ran.append(sql))

    with database.change(template.sha256) as change:
        change.announce(4)
        assert ran[-1].startswith("INSERT INTO files"), ran
        change.add(template)
        assert ran[-1].startswith("INSERT INTO versions"), ran
