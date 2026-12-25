"""Tests that a template and its file stay together, also when steps fail."""

from collections.abc import Iterator
import contextlib
import errno
import itertools
import os
import pathlib
import uuid

import pytest
import stores

from app import api_models
from app import errors
from app import file_folder
from app import template_store
from app.database import sqlite

_CONTENT = b"Marker4711" * 100


@pytest.fixture(name="store")
def _store(data_directory: pathlib.Path) -> template_store.TemplateStore:
    store = stores.store(data_directory)
    store.prepare()
    return store


def _add(
    store: template_store.TemplateStore, content: bytes = _CONTENT
) -> api_models.Template:
    template = stores.template(content)
    assert store.add(template, content) is None
    return template


def _refuse(directory: pathlib.Path, event: str) -> None:
    """Makes the database fail at a step, until `_allow`."""
    stores.query(
        directory,
        f"CREATE TRIGGER refuse BEFORE {event}"
        " BEGIN SELECT RAISE(ABORT, 'disk trouble'); END",
    )


def _allow(directory: pathlib.Path) -> None:
    stores.query(directory, "DROP TRIGGER refuse")


def _fails(*args: object, **kwargs: object) -> None:
    raise OSError(errno.EIO, "disk trouble")


def _cannot_flush(folder: file_folder.FileFolder, sha256: str) -> None:
    raise errors.StorageError("disk trouble")


def _report_failure_after(
    monkeypatch: pytest.MonkeyPatch, number: int
) -> None:
    """Makes one change report a failure although it was saved."""
    real = sqlite.Database.change
    count = itertools.count(1)

    @contextlib.contextmanager
    def change(
        database: sqlite.Database, sha256: str
    ) -> Iterator[sqlite.Change]:
        with real(database, sha256) as saved:
            yield saved
        if next(count) == number:
            raise errors.StorageError("reported")

    monkeypatch.setattr(sqlite.Database, "change", change)


def test_keeps_the_file_in_the_folder_and_not_in_the_database(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks where the bytes and the details are."""
    template = _add(store)

    path = stores.file_path(data_directory, template.sha256)
    assert path.read_bytes() == _CONTENT
    database = (data_directory / "templates.sqlite3").read_bytes()
    assert b"Marker4711" not in database
    assert str(data_directory).encode() not in database
    assert store.content(template.id) == _CONTENT
    assert store.get(template.id) == template


def test_keeps_one_template_for_one_file(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks that the answer is the template that has the file."""
    first = _add(store)

    assert store.add(stores.template(_CONTENT), _CONTENT) == first
    assert [summary.id for summary in store.summaries()] == [first.id]
    assert len(list((data_directory / "files").glob("??/*"))) == 1


def test_deletes_a_template_and_its_file(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks that nothing is left, and that the ID is then unknown."""
    template = _add(store)

    assert store.delete(template.id)

    assert not store.delete(template.id)
    assert store.content(template.id) is None
    assert not stores.leftovers(data_directory)


def test_knows_nothing_of_an_unknown_id(
    store: template_store.TemplateStore,
) -> None:
    """Checks the three operations that take an ID."""
    unknown = uuid.uuid4()

    assert store.get(unknown) is None
    assert store.content(unknown) is None
    assert not store.delete(unknown)


def test_a_file_used_by_an_unknown_table_stays(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks a later version's table, which this code knows nothing about."""
    template = _add(store)
    stores.query(
        data_directory,
        "CREATE TABLE bin (sha256 TEXT REFERENCES files (sha256))",
    )
    stores.query(data_directory, "INSERT INTO bin SELECT sha256 FROM templates")

    assert store.delete(template.id)
    store.prepare()

    path = stores.file_path(data_directory, template.sha256)
    assert path.read_bytes() == _CONTENT


_ADDING = {
    "saving the file's row": "INSERT ON files",
    "writing the file": (os, "fsync"),
    "renaming the file": (pathlib.Path, "replace"),
    "flushing the folder": (file_folder.FileFolder, "flush_folder"),
    "saving the template": "INSERT ON templates",
}


@pytest.mark.parametrize("step", _ADDING)
def test_a_failed_upload_leaves_nothing(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    step: str,
) -> None:
    """Checks that each step of adding cleans up, and that a retry works."""
    fault = _ADDING[step]
    with monkeypatch.context() as patch:
        if isinstance(fault, str):
            _refuse(data_directory, fault)
        else:
            owner, name = fault
            real = getattr(owner, name)
            calls = itertools.count()

            # Only once, so that the clean-up works.
            def fail_once(*args: object) -> object:
                if not next(calls):
                    if name == "flush_folder":
                        raise errors.StorageError("disk trouble")
                    _fails()
                return real(*args)

            patch.setattr(owner, name, fail_once)

        with pytest.raises(errors.StorageError):
            _add(store)

    assert not store.summaries()
    assert not stores.leftovers(data_directory)
    if isinstance(fault, str):
        _allow(data_directory)
    _add(store)
    assert not stores.templates_without_their_file(data_directory)


def test_a_retry_flushes_the_folder_again(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks a good file whose folder was never flushed."""
    flushed: list[str] = []

    with monkeypatch.context() as patch:
        # The clean-up fails too, so the good file stays.
        patch.setattr(file_folder.FileFolder, "flush_folder", _cannot_flush)
        with pytest.raises(errors.StorageError):
            _add(store)

    def record(folder: file_folder.FileFolder, sha256: str) -> None:
        flushed.append(sha256)

    monkeypatch.setattr(file_folder.FileFolder, "flush_folder", record)
    template = stores.template(_CONTENT)
    stores.file_path(data_directory, template.sha256).write_bytes(_CONTENT)

    store.add(template, _CONTENT)

    assert flushed == [template.sha256]


def test_a_failed_save_that_worked_keeps_the_file(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the clean-up leaves a template that was saved after all."""
    with monkeypatch.context() as patch:
        _report_failure_after(patch, 2)
        with pytest.raises(errors.StorageError):
            _add(store)

    assert not stores.templates_without_their_file(data_directory)
    assert store.add(stores.template(_CONTENT), _CONTENT) is not None


def test_a_failed_removal_can_be_tried_again(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks that everything stays when the template cannot be removed."""
    template = _add(store)
    _refuse(data_directory, "DELETE ON templates")

    with pytest.raises(errors.StorageError):
        store.delete(template.id)

    assert store.content(template.id) == _CONTENT
    _allow(data_directory)
    assert store.delete(template.id)
    assert not stores.leftovers(data_directory)


def test_a_removal_that_was_saved_leaves_the_file_for_the_next_start(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the file stays while a power cut could undo the removal."""
    template = _add(store)
    with monkeypatch.context() as patch:
        _report_failure_after(patch, 1)
        with pytest.raises(errors.StorageError):
            store.delete(template.id)

    assert not store.delete(template.id)
    assert stores.file_path(data_directory, template.sha256).exists()
    store.prepare()
    assert not stores.leftovers(data_directory)


@pytest.mark.parametrize(
    "fault",
    [
        (pathlib.Path, "unlink"),
        (file_folder.FileFolder, "flush_folder"),
        "DELETE ON files",
    ],
    ids=["removing the file", "flushing the folder", "removing the row"],
)
def test_deleted_although_the_file_stays(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fault: str | tuple[object, str],
) -> None:
    """Checks that a failed clean-up is only logged, and done at a start."""
    template = _add(store)
    with monkeypatch.context() as patch:
        if isinstance(fault, str):
            _refuse(data_directory, fault)
        else:
            owner, name = fault
            patch.setattr(
                owner, name, _cannot_flush if name == "flush_folder" else _fails
            )

        assert store.delete(template.id)
        assert store.get(template.id) is None
        # A start with the same fault still starts.
        store.prepare()

    assert template.sha256 in caplog.text
    if isinstance(fault, str):
        _allow(data_directory)
    store.prepare()
    assert not stores.leftovers(data_directory)
