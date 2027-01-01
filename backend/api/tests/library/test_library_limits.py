"""Tests when an upload is refused because the library or its disk is full."""

from collections.abc import Callable, Iterator
from concurrent import futures
import contextlib
import errno
import itertools
import os
import pathlib
import shutil
import threading
import types
from unittest import mock

import apps
import documents
import failing_disk
from fastapi import testclient
import httpx2
import pytest
import stores

from app import api_models
from app import config
from app import errors
from app.library import file_folder
from app.library import template_store
from app.library.database import operations

_GIGABYTE = 1024**3
_LIBRARY_FULL = {
    "code": "library_full",
    "message": (
        "The library is full. Open the recycle bin and delete templates for"
        " good, then try again. If it is empty, first delete templates that"
        " nobody needs."
    ),
}
_DISK_FULL = {
    "code": "disk_full",
    "message": (
        "The disk of the app is almost full. Ask the person who runs the app"
        " to make room."
    ),
}


def _document(name: str) -> bytes:
    return documents.docx(documents.paragraph(f"{{{{{name}}}}}"))


_FIRST = _document("a")
_SECOND = _document("b")


@contextlib.contextmanager
def _client(
    directory: pathlib.Path, limit_bytes: int
) -> Iterator[testclient.TestClient]:
    application = apps.create(directory, limit_bytes=limit_bytes)
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        yield client


def _names(client: testclient.TestClient) -> list[str]:
    listed = api_models.TemplateList.model_validate(
        client.get("/api/templates").json()
    )
    return sorted(template.name for template in listed.templates)


def _identifier(response: httpx2.Response) -> str:
    return str(api_models.Template.model_validate(response.json()).id)


def _require_reading_filling_and_deleting(
    client: testclient.TestClient, identifier: str
) -> None:
    assert client.get("/api/templates").status_code == 200
    address = f"/api/templates/{identifier}"
    assert client.get(address).status_code == 200
    filled = client.post(
        f"{address}/documents", json={"format": "word", "answers": {}}
    )
    assert filled.status_code == 200
    assert client.delete(address).status_code == 204
    in_the_bin = f"/api/recycle-bin/{identifier}"
    assert client.delete(in_the_bin).status_code == 204


def _free(
    monkeypatch: pytest.MonkeyPatch,
    free_of: Callable[[pathlib.Path], int],
) -> None:
    """Makes the system report this much free room at each path."""

    def usage(path: pathlib.Path) -> types.SimpleNamespace:
        return types.SimpleNamespace(free=free_of(pathlib.Path(path)))

    monkeypatch.setattr(shutil, "disk_usage", usage)


def test_refuses_at_the_limit_and_deleting_still_works(
    data_directory: pathlib.Path,
) -> None:
    """Checks the refusal, what it leaves, and that the rest goes on."""
    with _client(data_directory, len(_FIRST)) as client:
        first = stores.upload(client, _FIRST, "First.docx")
        assert first.status_code == 201

        refused = stores.upload(client, _SECOND, "Second.docx")

        assert refused.status_code == 503
        assert refused.json() == _LIBRARY_FULL
        assert not stores.leftovers(data_directory)
        _require_reading_filling_and_deleting(client, _identifier(first))
        assert stores.upload(client, _SECOND).status_code == 201


@pytest.mark.parametrize("low", ["data", "files"])
def test_refuses_when_the_disk_is_nearly_full(
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    low: str,
) -> None:
    """Checks the database's disk and the files', which may be two."""
    with _client(data_directory, _GIGABYTE) as client:
        first = stores.upload(client, _FIRST, "First.docx")
        lacking = data_directory if low == "data" else data_directory / "files"
        _free(
            monkeypatch,
            lambda path: _GIGABYTE - 1 if path == lacking else 2 * _GIGABYTE,
        )

        refused = stores.upload(client, _SECOND, "Second.docx")

        assert refused.status_code == 503
        assert refused.json() == _DISK_FULL
        assert not stores.leftovers(data_directory)
        _require_reading_filling_and_deleting(client, _identifier(first))


def test_one_gigabyte_of_free_room_is_enough(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks the edge of the reserve."""
    with _client(data_directory, _GIGABYTE) as client:
        _free(monkeypatch, lambda _: _GIGABYTE)

        assert stores.upload(client, _FIRST).status_code == 201


def test_the_same_file_again_needs_no_room(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a stored file at the limit, on a disk that is nearly full."""
    with _client(data_directory, len(_FIRST)) as client:
        assert stores.upload(client, _FIRST).status_code == 201
        _free(monkeypatch, lambda _: 0)

        assert stores.upload(client, _FIRST).status_code == 200


@pytest.mark.parametrize("limit_bytes", [len(_FIRST), 1])
def test_repairs_a_damaged_file_at_the_limit(
    data_directory: pathlib.Path, limit_bytes: int
) -> None:
    """Checks that a repair takes no room of the library's."""
    with _client(data_directory, _GIGABYTE) as client:
        first = stores.upload(client, _FIRST)
    template = api_models.Template.model_validate(first.json())
    path = stores.file_path(data_directory, template.sha256)
    path.write_bytes(b"damaged")

    with _client(data_directory, limit_bytes) as client:
        assert stores.upload(client, _FIRST).status_code == 200

    assert path.read_bytes() == _FIRST


def test_a_limit_below_the_present_size(
    data_directory: pathlib.Path,
) -> None:
    """Checks that only new files are refused, until enough is deleted."""
    with _client(data_directory, _GIGABYTE) as client:
        first = stores.upload(client, _FIRST, "First.docx")
        assert stores.upload(client, _SECOND, "Second.docx").status_code == 201

    with _client(data_directory, 1) as client:
        assert _names(client) == ["First", "Second"]
        assert stores.upload(client, _FIRST).status_code == 200
        refused = stores.upload(client, _document("c"))
        assert refused.json() == _LIBRARY_FULL
        _require_reading_filling_and_deleting(client, _identifier(first))
        assert _names(client) == ["Second"]


def _sizes(directory: pathlib.Path) -> int:
    ((total,),) = stores.query(directory, "SELECT total(size) FROM files")
    assert isinstance(total, float)
    return int(total)


def _content(number: int) -> bytes:
    return f"{number:04}".encode() * 25


def _try_to_add(store: template_store.TemplateStore, content: bytes) -> bool:
    try:
        store.add(stores.template(content), content)
    except errors.RefusedError as error:
        assert error.code == api_models.ErrorCode.LIBRARY_FULL
        return False
    return True


def _store(directory: pathlib.Path, files: int) -> template_store.TemplateStore:
    """Opens a store that has room for this many files of `_content`.

    Returns:
        The store, started.
    """
    store = stores.store(directory, limit_bytes=files * len(_content(0)))
    store.prepare()
    return store


def test_uploads_at_once_never_pass_the_limit_together(
    data_directory: pathlib.Path,
) -> None:
    """Runs two copies of the store, which only the database keeps apart."""
    copies = [_store(data_directory, 3), _store(data_directory, 3)]
    start = threading.Barrier(12)

    def add(number: int) -> bool:
        start.wait()
        return _try_to_add(copies[number % 2], _content(number))

    with futures.ThreadPoolExecutor(12) as pool:
        added = list(pool.map(add, range(12)))

    assert sum(added) == 3
    assert len(copies[0].summaries()) == 3
    assert _sizes(data_directory) == 3 * len(_content(0))
    assert not stores.leftovers(data_directory)


@pytest.mark.parametrize("fails", [False, True], ids=["saved", "failed"])
def test_an_upload_that_ends_while_another_waits(
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    fails: bool,
) -> None:
    """Holds one upload at its write, while a second waits for its turn."""
    store = _store(data_directory, 1)
    writing = threading.Event()
    go_on = threading.Event()
    real = file_folder.FileFolder.write

    def write(
        files: file_folder.FileFolder, sha256: str, content: bytes
    ) -> None:
        if content == _content(1):
            writing.set()
            assert go_on.wait(10)
            if fails:
                raise errors.StorageError("disk trouble")
        real(files, sha256, content)

    monkeypatch.setattr(file_folder.FileFolder, "write", write)

    with futures.ThreadPoolExecutor(2) as pool:
        first = pool.submit(_try_to_add, store, _content(1))
        assert writing.wait(10)
        second = pool.submit(_try_to_add, store, _content(2))
        with pytest.raises(TimeoutError):
            second.result(0.3)
        go_on.set()
        if fails:
            with pytest.raises(errors.StorageError, match="disk trouble"):
                first.result()
        else:
            assert first.result()
        # The room is the second one's only if the first gave it up.
        assert second.result() == fails

    assert len(store.summaries()) == 1
    assert not stores.leftovers(data_directory)


def _between_the_steps_of_adding(
    monkeypatch: pytest.MonkeyPatch, meanwhile: Callable[[], None]
) -> None:
    """Runs something once, after an upload has saved that its file may be."""
    real = operations.Database.change
    count = itertools.count(1)

    @contextlib.contextmanager
    def change(
        database: operations.Database, sha256: str
    ) -> Iterator[operations.Change]:
        with real(database, sha256) as saved:
            yield saved
        if next(count) == 1:
            meanwhile()

    monkeypatch.setattr(operations.Database, "change", change)


def test_a_clean_up_during_an_upload_never_passes_the_limit(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lets a second upload clear away the row that a first one has saved."""
    store = _store(data_directory, 1)
    second: list[bool] = []
    _between_the_steps_of_adding(
        monkeypatch,
        lambda: second.append(_try_to_add(store, _content(2))),
    )

    first = _try_to_add(store, _content(1))

    assert [first, *second] == [False, True]
    assert _sizes(data_directory) == len(_content(0))
    assert not stores.leftovers(data_directory)


def test_leftovers_do_not_fill_the_library(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks rows that failed clean-ups left, in an empty library."""
    store = _store(data_directory, 2)
    broken = mock.Mock(side_effect=errors.StorageError("disk trouble"))
    with monkeypatch.context() as patch:
        patch.setattr(file_folder.FileFolder, "write", broken)
        patch.setattr(file_folder.FileFolder, "remove", broken)
        for number in (1, 2):
            with pytest.raises(errors.StorageError):
                _try_to_add(store, _content(number))
    assert _sizes(data_directory) == 2 * len(_content(0))

    assert _try_to_add(store, _content(3))

    assert _sizes(data_directory) == len(_content(0))


def test_a_disk_that_fills_after_the_check_is_told_apart(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a write without room, although there was enough before."""
    with _client(data_directory, _GIGABYTE) as client:
        real = os.fsync
        failures = [OSError(errno.ENOSPC, "No space left")]

        def fsync(descriptor: int) -> None:
            if failures:
                raise failures.pop()
            real(descriptor)

        with monkeypatch.context() as patch:
            patch.setattr(os, "fsync", fsync)
            refused = stores.upload(client, _FIRST)

        assert refused.status_code == 503
        assert refused.json() == _DISK_FULL
        assert not stores.leftovers(data_directory)
        assert stores.upload(client, _FIRST).status_code == 201


@pytest.mark.parametrize("stays", [False, True], ids=["once", "stays"])
def test_each_step_of_adding_can_find_the_disk_full(
    tmp_path: pathlib.Path, stays: bool
) -> None:
    """Fails each write, flush and rename in turn, then tries again."""
    step = 0
    failed = True
    while failed:
        step += 1
        directory = tmp_path / str(step)
        store = _store(directory, 1)
        with pytest.MonkeyPatch.context() as patch:
            disk = failing_disk.FailingDisk(
                patch, step, errno.ENOSPC, stays=stays
            )
            with contextlib.suppress(errors.DiskFullError):
                _try_to_add(store, _content(1))
            failed = disk.failed

        assert not stores.templates_without_their_file(directory)
        assert _try_to_add(store, _content(1))

    assert step > 4


def test_an_unreadable_free_space_answer_refuses_the_upload(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that nothing is written when the room is not known."""
    with _client(data_directory, _GIGABYTE) as client:
        monkeypatch.setattr(
            shutil, "disk_usage", mock.Mock(side_effect=OSError("no answer"))
        )

        refused = stores.upload(client, _FIRST)

        assert refused.status_code == 503
        assert "storage_unavailable" in refused.text
        assert not stores.leftovers(data_directory)
        assert client.get("/api/templates").status_code == 200


@pytest.mark.parametrize(
    ("value", "gigabytes"),
    [(None, 50), ("", 50), ("1", 1), ("050", 50), ("2000", 2000)],
)
def test_reads_the_limit_setting(
    monkeypatch: pytest.MonkeyPatch, value: str | None, gigabytes: int
) -> None:
    """Checks the default and whole numbers."""
    monkeypatch.delenv("DOCGEN_LIBRARY_LIMIT_GB", raising=False)
    if value is not None:
        monkeypatch.setenv("DOCGEN_LIBRARY_LIMIT_GB", value)

    assert config.read_library_limit() == gigabytes * _GIGABYTE


@pytest.mark.parametrize(
    "value",
    [
        *("0", "-1", "1.5", "50GB", " 5", "+5", "5_000", "abc"),
        "\u00b2",
        "9" * 5000,
    ],
)
def test_refuses_a_wrong_limit_setting(
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    """Checks that the start stops, says why and touches nothing."""
    monkeypatch.setenv("DOCGEN_LIBRARY_LIMIT_GB", value)

    with (
        pytest.raises(errors.StartError, match="DOCGEN_LIBRARY_LIMIT_GB"),
        stores.client(data_directory),
    ):
        pass

    assert not data_directory.exists()
