"""Tests that a template and its file stay together, also when steps fail."""

from collections.abc import Iterator
from concurrent import futures
import contextlib
import errno
import itertools
import os
import pathlib
import unicodedata
from unittest import mock
import uuid

import bins
import pytest
import stores

from app import api_models
from app import errors
from app.library import file_folder
from app.library import template_names
from app.library import template_store
from app.library.database import operations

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
    assert store.add(template, content).id == template.id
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


_FAILS = mock.Mock(side_effect=OSError(errno.EIO, "disk trouble"))
_CANNOT_FLUSH = mock.Mock(side_effect=errors.StorageError("disk trouble"))


def _report_failure_after(monkeypatch: pytest.MonkeyPatch, number: int) -> None:
    """Makes one change report a failure although it was saved."""
    real = operations.Database.change
    count = itertools.count(1)

    @contextlib.contextmanager
    def change(
        database: operations.Database, sha256: str
    ) -> Iterator[operations.Change]:
        with real(database, sha256) as saved:
            yield saved
        if next(count) == number:
            raise errors.StorageError("reported")

    monkeypatch.setattr(operations.Database, "change", change)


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

    assert bins.remove(store, template.id)

    assert not bins.remove(store, template.id)
    assert store.content(template.id) is None
    assert not stores.leftovers(data_directory)


def test_knows_nothing_of_an_unknown_id(
    store: template_store.TemplateStore,
) -> None:
    """Checks the three operations that take an ID."""
    unknown = uuid.uuid4()

    assert store.get(unknown) is None
    assert store.content(unknown) is None
    assert not bins.remove(store, unknown)


def test_a_file_used_by_an_unknown_table_stays(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks a later version's table, which this code knows nothing about."""
    template = _add(store)
    stores.query(
        data_directory,
        "CREATE TABLE bin (sha256 TEXT REFERENCES files (sha256))",
    )
    stores.query(data_directory, "INSERT INTO bin SELECT sha256 FROM versions")

    assert bins.remove(store, template.id)
    store.prepare()

    path = stores.file_path(data_directory, template.sha256)
    assert path.read_bytes() == _CONTENT


_ADDING: dict[str, str | tuple[object, str]] = {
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
                        _CANNOT_FLUSH()
                    _FAILS()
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
    with monkeypatch.context() as patch:
        # The clean-up fails too, so the good file stays.
        patch.setattr(file_folder.FileFolder, "flush_folder", _CANNOT_FLUSH)
        with pytest.raises(errors.StorageError):
            _add(store)

    flush = mock.Mock()
    monkeypatch.setattr(file_folder.FileFolder, "flush_folder", flush)
    template = stores.template(_CONTENT)
    stores.file_path(data_directory, template.sha256).write_bytes(_CONTENT)

    store.add(template, _CONTENT)

    flush.assert_called_once_with(template.sha256)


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
    again = stores.template(_CONTENT)
    assert store.add(again, _CONTENT).id != again.id


def test_a_failed_removal_can_be_tried_again(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks that everything stays when the template cannot be removed."""
    template = _add(store)
    bins.of(store).move(template.id)
    _refuse(data_directory, "DELETE ON templates")

    with pytest.raises(errors.StorageError):
        bins.of(store).delete_for_good(template.id)

    assert bins.of(store).restore(template.id) == template
    assert store.content(template.id) == _CONTENT
    _allow(data_directory)
    assert bins.remove(store, template.id)
    assert not stores.leftovers(data_directory)


def test_a_removal_that_was_saved_leaves_the_file_for_the_next_start(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that the file stays while a power cut could undo the removal."""
    template = _add(store)
    bins.of(store).move(template.id)
    with monkeypatch.context() as patch:
        stores.report_failure_after_writing(patch)
        with pytest.raises(errors.StorageError):
            bins.of(store).delete_for_good(template.id)

    assert not bins.remove(store, template.id)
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
                owner, name, _CANNOT_FLUSH if name == "flush_folder" else _FAILS
            )

        assert bins.remove(store, template.id)
        assert store.get(template.id) is None
        # A start with the same fault still starts.
        store.prepare()

    assert template.sha256 in caplog.text
    if isinstance(fault, str):
        _allow(data_directory)
    store.prepare()
    assert not stores.leftovers(data_directory)


def _upload(store: template_store.TemplateStore, name: str, number: int) -> str:
    content = f"{name} {number}".encode()
    return store.add(stores.template(content, name), content).name


def test_numbers_a_name_that_a_template_has(
    store: template_store.TemplateStore,
) -> None:
    """Checks the next free number, also beside names that have one."""
    names = [
        _upload(store, name, number)
        for number, name in enumerate(
            ["Invoice", "Invoice (2)", "invoice", "Invoice", "Invoice (2)"]
        )
    ]

    assert names == [
        "Invoice",
        "Invoice (2)",
        "invoice (3)",
        "Invoice (4)",
        "Invoice (2) (2)",
    ]


def test_compares_names_without_capitals_spaces_or_ways_of_writing(
    store: template_store.TemplateStore,
) -> None:
    """Checks two ways of writing an accent, and other kinds of spaces."""
    decomposed = unicodedata.normalize("NFD", "r\u00e9sum\u00e9")
    given = [
        "R\u00e9sum\u00e9",
        "R\u00c9SUM\u00c9",
        "  r\u00e9sum\u00e9 ",
        decomposed,
        "R\u00e9sum\u00e9\N{NO-BREAK SPACE}",
        "Resume",
    ]

    names = [_upload(store, name, number) for number, name in enumerate(given)]

    assert names == [
        "R\u00e9sum\u00e9",
        "R\u00c9SUM\u00c9 (2)",
        "  r\u00e9sum\u00e9 (3)",
        f"{decomposed} (4)",
        "R\u00e9sum\u00e9 (5)",
        "Resume",
    ]


def test_a_numbered_name_is_shortened_to_fit(
    store: template_store.TemplateStore,
) -> None:
    """Checks a name of the longest length that a file name allows."""
    longest = "a" * template_names.MAX_LENGTH

    assert _upload(store, longest, 1) == longest
    assert _upload(store, longest, 2) == "a" * 251 + " (2)"
    assert _upload(store, longest, 3) == "a" * 251 + " (3)"


def test_uploads_of_one_name_at_once_get_different_names(
    store: template_store.TemplateStore,
) -> None:
    """Checks 20 uploads with other capitals, spaces and accents."""
    decomposed = unicodedata.normalize("NFD", "café menu")
    spellings = ["Café menu", "CAFÉ MENU", " café  menu", decomposed] * 5

    with futures.ThreadPoolExecutor(len(spellings)) as pool:
        names = list(pool.map(_upload, [store] * 20, spellings, range(20)))

    keys = {template_names.name_key(name) for name in names}
    assert keys == {
        "café menu",
        *(f"café menu ({number})" for number in range(2, 21)),
    }
