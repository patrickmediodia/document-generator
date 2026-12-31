"""Tests preparation and recovery of private gallery PDFs."""

import asyncio
from collections.abc import Iterator
from concurrent import futures
import contextlib
import datetime
import multiprocessing
import os
import pathlib
import signal
import threading
from unittest import mock
import uuid

import backups
import bins
import prepared
import pytest
import stores

from app import errors
from app.library import gallery
from app.library import gallery_generation
from app.library import gallery_reader
from app.library import template_store

_PDF = b"%PDF-1.7\nblank\n%%EOF\n"


@pytest.fixture(name="store")
def _store(data_directory: pathlib.Path) -> template_store.TemplateStore:
    store = stores.store(data_directory)
    store.prepare()
    return store


def test_reconcile(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A restart discovers only the winner of duplicate uploads."""
    ready = threading.Barrier(2)
    notified = mock.Mock()

    def upload(client: template_store.TemplateStore) -> uuid.UUID:
        client.on_commit = notified
        candidate = stores.template(stores.LETTER)
        ready.wait(timeout=5)
        return client.add(candidate, stores.LETTER).id

    with futures.ThreadPoolExecutor(max_workers=2) as pool:
        left = pool.submit(upload, store)
        right = pool.submit(upload, stores.store(data_directory))
        winner = left.result()
        assert right.result() == winner
    notified.assert_called_once_with()
    worker = gallery.Gallery(stores.store(data_directory), data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert worker.read(winner) is None
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    assert worker.read(winner) == _PDF
    assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    render.assert_awaited_once_with(winner, stores.LETTER)


def test_damaged_ids(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A full page of unreadable IDs cannot hide a later upload."""
    for number in range(32):
        content = bytes([number])
        store.add(stores.template(content), content)
    winner = store.add(stores.template(stores.LETTER), stores.LETTER).id
    stores.query(
        data_directory,
        "UPDATE templates SET id = '!' || id WHERE id != ?",
        str(winner),
    )
    stores.query(
        data_directory,
        "UPDATE versions SET template_id = '!' || template_id "
        "WHERE template_id != ?",
        str(winner),
    )
    worker = gallery.Gallery(stores.store(data_directory), data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    render.assert_awaited_once_with(winner, stores.LETTER)
    assert worker.read(winner) == _PDF


@contextlib.contextmanager
def _blocked_rename(directory: pathlib.Path, detached: bool) -> Iterator[None]:
    folder = directory / "gallery"
    offline = directory / "offline"
    if detached:
        folder.rename(offline)
    try:
        with mock.patch.object(
            os, "replace", side_effect=PermissionError
        ) as replace:
            yield
            if not detached:
                replace.assert_called_once()
    finally:
        if detached:
            offline.rename(folder)


@pytest.mark.parametrize("detached", [False, True])
@pytest.mark.parametrize("attempts", [1, 2, 3])
def test_retirement_preserves_records(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    detached: bool,
    attempts: int,
) -> None:
    """Revoking a lease preserves other PDFs and retry limits on restart."""
    clock = bins.Clock()
    worker = gallery.Gallery(store, data_directory, clock)
    ready = store.add(stores.template(stores.LETTER), stores.LETTER)
    assert asyncio.run(worker.run_once(prepared.fixed(_PDF))) == 1
    failed = store.add(stores.template(b"failed"), b"failed")
    invalid = mock.AsyncMock(return_value=b"invalid")
    for seconds in [0, 30, 300][:attempts]:
        clock.time += datetime.timedelta(seconds=seconds)
        assert asyncio.run(worker.run_once(prepared.render(invalid))) == 0
    assert invalid.await_count == attempts
    moving = store.add(stores.template(b"moving"), b"moving")

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert identifier == moving.id and content == b"moving"
        with _blocked_rename(data_directory, detached):
            bins.of(store, clock).move(identifier)
        return _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == 0
    assert [item.id for item in bins.of(store, clock).entries()] == [moving.id]
    restarted = gallery.Gallery(
        stores.store(data_directory), data_directory, clock
    )
    if attempts == 3:
        clock.time += datetime.timedelta(days=1)
    assert asyncio.run(restarted.run_once(prepared.render(invalid))) == 0
    assert invalid.await_count == attempts
    assert restarted.read(ready.id) == _PDF
    if attempts < 3:
        clock.time += datetime.timedelta(seconds=30 if attempts == 1 else 300)
        assert asyncio.run(restarted.run_once(prepared.render(invalid))) == 0
        assert invalid.await_count == attempts + 1
        invalid.assert_awaited_with(failed.id, b"failed")


@pytest.mark.parametrize("detached", [False, True])
def test_failed_revocation(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    detached: bool,
) -> None:
    """A lease cleanup failure cannot block a move or revive a stale job."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    bin_ = bins.of(stores.store(data_directory), bins.Clock())
    restored = mock.Mock()

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert identifier == original.id and content == stores.LETTER
        with _blocked_rename(data_directory, detached):
            bin_.move(identifier)
            assert [item.id for item in bin_.entries()] == [identifier]
            bin_.restore(identifier)
        assert store.content(identifier) == stores.LETTER
        restored()
        return _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == 0
    restored.assert_called_once()
    assert worker.read(original.id) is None
    assert asyncio.run(worker.run_once(prepared.fixed(_PDF))) == 1
    assert worker.read(original.id) == _PDF


@pytest.mark.parametrize("action", ["restore", "delete", "expire"])
def test_late_completion(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    action: str,
) -> None:
    """A move retires the running lease even if restore wins the race."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    clock = bins.Clock()
    bin_ = bins.of(stores.store(data_directory), clock)

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert content == stores.LETTER
        bin_.move(identifier)
        if action == "restore":
            bin_.restore(identifier)
        elif action == "delete":
            bin_.delete_for_good(identifier)
        else:
            for _ in range(31):
                clock.pass_days(1)
                bins.day_count(data_directory, clock).run()
        return _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == 0
    assert worker.read(original.id) is None
    assert not list((data_directory / "gallery").glob("*.pdf"))
    assert not list((data_directory / "gallery").glob("*.png"))


@pytest.mark.parametrize("action", ["restore", "delete", "expire"])
def test_after_publish(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    action: str,
) -> None:
    """A binned file stays hidden, then is rechecked or purged."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    clock = bins.Clock()
    bin_ = bins.of(store, clock)
    bin_.move(original.id)
    assert worker.read(original.id) is None
    with pytest.raises(errors.RefusedError):
        worker.reader.pin(original.id, picture=True)
    if action == "restore":
        bin_.restore(original.id)
        assert (
            worker.reader.pin(original.id, picture=True).content == prepared.PNG
        )
        assert asyncio.run(worker.run_once(prepared.render(render))) == 0
        render.assert_awaited_once()
        assert worker.read(original.id) == _PDF
        return
    if action == "delete":
        bin_.delete_for_good(original.id)
    else:
        for _ in range(31):
            clock.pass_days(1)
            bins.day_count(data_directory, clock).run()
    asyncio.run(worker.run_once(prepared.render(render)))
    assert not list((data_directory / "gallery").glob("*.pdf"))
    assert not list((data_directory / "gallery").glob("*.png"))


@pytest.mark.parametrize(
    "pause",
    [None, b"junk", b"%PDF-" + bytes(25 * 1024**2)],
    ids=["offline", "invalid", "oversize"],
)
def test_retry(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    pause: bytes | None,
) -> None:
    """Retries persist through restarts. Offline never spends an attempt."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    render = mock.AsyncMock(return_value=pause)
    clock = bins.Clock()
    counts = range(1, 8) if pause is None else [1, 1, 1, 2, 2, 3, 3]
    for seconds, count in zip([0, 0, 29, 1, 299, 1, 3600], counts, strict=True):
        clock.time += datetime.timedelta(seconds=seconds)
        worker = gallery.Gallery(store, data_directory, clock)
        assert asyncio.run(worker.run_once(prepared.render(render))) == 0
        assert worker.read(original.id) is None
        assert render.await_count == count
    if pause is not None:
        worker.requeue(original.id)
    render.return_value = _PDF
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1


def test_space(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A job waits for space for staging and the library reserve."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    with mock.patch(
        "os.fstatvfs", return_value=mock.Mock(f_bavail=1024**3, f_frsize=1)
    ):
        assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    render.assert_not_awaited()
    space = data_directory / "gallery" / "reserved"
    with space.open("wb") as file:
        file.truncate(2 * 1024**3)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    space.unlink()
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    assert worker.read(original.id) == _PDF


def test_recovery(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A backup recovers only originals and revokes old gallery records."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    folders = backups.Folders(data_directory, data_directory.parent / "backup")
    folders.backup.mkdir()
    name = folders.save()
    for entry in folders.backup.rglob("*"):
        if entry.is_file():
            assert _PDF not in entry.read_bytes()
            assert prepared.PNG not in entry.read_bytes()
    assert folders.run("restore", name).code == 0
    assert backups.contents(data_directory) == {stores.LETTER}
    with pytest.raises(gallery_reader.Unavailable):
        worker.reader.pin(original.id, picture=True)
    assert worker.read(original.id) is None
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    assert worker.read(original.id) == _PDF
    assert worker.reader.pin(original.id, picture=True).content == prepared.PNG
    assert "%PDF-" not in caplog.text
    assert "IHDR" not in caplog.text


def test_recovery_at_quota(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A revoked record cannot consume the last room for staging forever."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF + bytes(2 * 1024**2))
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    folders = backups.Folders(data_directory, data_directory.parent / "backup")
    folders.backup.mkdir()
    name = folders.save()
    reserved = data_directory / "gallery" / "reserved"
    with reserved.open("wb") as file:
        file.truncate(2 * 1024**3 - 26 * 1024**2)
    assert folders.run("restore", name).code == 0
    assert worker.read(original.id) is None
    render.return_value = _PDF
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    assert worker.read(original.id) == _PDF
    assert reserved.exists()
    assert store.content(original.id) == stores.LETTER


def test_start_and_wake(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """An upload behind the scan cursor needs a wake to start a new scan."""
    worker = gallery.Gallery(store, data_directory)
    first = stores.template(stores.LETTER)
    first.id = uuid.UUID(int=2)
    store.add(first, stores.LETTER)

    async def exercise() -> None:
        seen: asyncio.Queue[uuid.UUID] = asyncio.Queue()

        async def render(identifier: uuid.UUID, content: bytes) -> bytes:
            assert content
            seen.put_nowait(identifier)
            return _PDF

        task = asyncio.create_task(worker.run(prepared.render(render)))
        try:
            assert await asyncio.wait_for(seen.get(), 2) == first.id
            second = stores.template(b"second")
            second.id = uuid.UUID(int=1)
            store.add(second, b"second")
            assert await asyncio.wait_for(seen.get(), 2) == second.id
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(exercise())


def test_repair(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Checks corruption, links, and a lost original."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    record = data_directory / "gallery" / f"{original.id}.pdf"
    record.write_bytes(record.read_bytes()[:-1] + b"!")
    assert worker.read(original.id) is None
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    record.unlink()
    path = stores.file_path(data_directory, original.sha256)
    record.symlink_to(path)
    assert worker.read(original.id) is None
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    assert path.read_bytes() == stores.LETTER
    path.write_bytes(b"broken")
    assert worker.read(original.id) is None


def test_slot(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Another worker cannot take the slot during rendering."""
    store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    second = gallery.Gallery(stores.store(data_directory), data_directory)

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert identifier and content
        render = mock.AsyncMock(return_value=_PDF)
        assert await second.run_once(prepared.render(render)) == 0
        render.assert_not_awaited()
        return _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == 1


def _crash(directory: pathlib.Path, call: str) -> None:
    worker = gallery.Gallery(stores.store(directory), directory)

    def interrupt(*_args: object, **_kwargs: object) -> None:
        os.kill(os.getpid(), signal.SIGKILL)

    with mock.patch.object(os, call, interrupt):
        asyncio.run(worker.run_once(prepared.fixed(_PDF)))


def test_crashes(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """Loses a process before rename and again during abandoned cleanup."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    asyncio.run(worker.run_once(prepared.fixed(None)))
    for call in ["replace", "unlink"]:
        child = multiprocessing.get_context("spawn").Process(
            target=_crash, args=(data_directory, call)
        )
        child.start()
        child.join(15)
        assert child.exitcode == -signal.SIGKILL
        assert (data_directory / "gallery" / "stage").is_file()
        assert worker.read(original.id) is None
        assert store.content(original.id) == stores.LETTER
    assert asyncio.run(worker.run_once(prepared.fixed(_PDF))) == 1
    assert worker.read(original.id) == _PDF


def test_failed_purge(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A failed purge is retried across restarts without following links."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    record = data_directory / "gallery" / f"{original.id}.pdf"
    assert bins.remove(store, original.id)
    with mock.patch.object(os, "unlink", side_effect=PermissionError):
        assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    assert record.exists()
    assert worker.read(original.id) is None
    restarted = gallery.Gallery(stores.store(data_directory), data_directory)
    assert asyncio.run(restarted.run_once(prepared.render(render))) == 0
    assert not record.exists()


@pytest.mark.parametrize("generation", ["gallery.key", "gallery.retired"])
def test_generation_changed(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    generation: str,
) -> None:
    """Changing the generation during a render discards that completion."""
    original = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert identifier == original.id and content == stores.LETTER
        (data_directory / generation).write_bytes(os.urandom(32))
        return _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == 0
    assert worker.read(original.id) is None


@pytest.mark.parametrize("damage", [b"", b"bad", None])
def test_corrupt_generation(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    damage: bytes | None,
) -> None:
    """An invalid key cannot strand private files or prevent rebuilding."""
    deleted = store.add(stores.template(stores.LETTER), stores.LETTER)
    kept = store.add(stores.template(bytes(32)), bytes(32))
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 2
    key = data_directory / "gallery.key"
    if damage is None:
        key.unlink()
        key.symlink_to(stores.file_path(data_directory, kept.sha256))
    else:
        key.write_bytes(damage)
    assert worker.read(kept.id) is None
    assert bins.remove(store, deleted.id)
    folder = data_directory / "gallery"
    (folder / "stage").touch()
    (folder / f"{kept.id}.lease").touch()
    restarted = gallery.Gallery(stores.store(data_directory), data_directory)
    assert asyncio.run(restarted.run_once(None)) == 0
    assert list(folder.iterdir()) == [folder / "owner"]
    assert asyncio.run(restarted.run_once(prepared.render(render))) == 1
    assert restarted.read(kept.id) == _PDF
    assert not key.is_symlink()
    assert store.content(kept.id) == bytes(32)


def test_unavailable_generation(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A temporary error allows orphan cleanup and preserves live records."""
    deleted = store.add(stores.template(stores.LETTER), stores.LETTER)
    kept = store.add(stores.template(b"second"), b"second")
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 2
    assert bins.remove(store, deleted.id)
    with mock.patch.object(
        gallery_generation, "generation", side_effect=PermissionError
    ):
        assert asyncio.run(worker.run_once(prepared.render(render))) == 0
        assert worker.read(kept.id) is None
    assert not (data_directory / "gallery" / f"{deleted.id}.pdf").exists()
    assert worker.read(kept.id) == _PDF


@pytest.mark.parametrize(
    "occupied",
    [
        "gallery",
        "gallery.key",
        "gallery.key.part",
        "gallery.retired",
        "gallery.owner",
    ],
)
def test_collision(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    occupied: str,
) -> None:
    """First start, binning and recovery leave unrelated files intact."""
    template = store.add(stores.template(stores.LETTER), stores.LETTER)
    folders = backups.Folders(data_directory, data_directory.parent / "backup")
    folders.backup.mkdir()
    name = folders.save()
    target = data_directory / occupied
    if occupied == "gallery":
        target.mkdir()
        paths = [
            target / entry
            for entry in (
                "stage",
                "retired",
                f"{template.id}.pdf",
                f"{template.id}.png",
            )
        ]
    else:
        paths = [target]
    for path in paths:
        path.write_bytes(b"x" * 32)
    worker = gallery.Gallery(store, data_directory)
    assert asyncio.run(worker.run_once(None)) == 0
    assert all(path.read_bytes() == b"x" * 32 for path in paths)
    bins.of(store, bins.Clock()).move(template.id)
    assert folders.run("restore", name).code == 0
    assert all(path.read_bytes() == b"x" * 32 for path in paths)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    render.assert_not_awaited()
    assert all(path.read_bytes() == b"x" * 32 for path in paths)


@pytest.mark.parametrize("count", [1, 32])
def test_damaged_text(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    count: int,
) -> None:
    """Undecodable TEXT cannot hide a neighbor or strand the page cursor."""
    for number in range(count):
        content = bytes([number])
        store.add(stores.template(content), content)
    winner = store.add(stores.template(stores.LETTER), stores.LETTER).id
    stores.query(
        data_directory,
        "UPDATE templates SET id = CAST(x'21ff' || id AS TEXT) WHERE id != ?",
        str(winner),
    )
    stores.query(
        data_directory,
        "UPDATE versions SET template_id=CAST(x'21ff' || template_id AS TEXT) "
        "WHERE template_id != ?",
        str(winner),
    )
    worker = gallery.Gallery(stores.store(data_directory), data_directory)
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    render.assert_awaited_once_with(winner, stores.LETTER)
    assert worker.read(winner) == _PDF


def _uploads(
    store: template_store.TemplateStore, count: int
) -> list[uuid.UUID]:
    return sorted(
        store.add(stores.template(bytes([i])), bytes([i])).id
        for i in range(count)
    )


def test_mixed_batch(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A revoked lease leaves later retries and publications intact."""
    first, second, *rest = _uploads(store, 33)
    clock = bins.Clock()
    worker = gallery.Gallery(store, data_directory, clock)
    bin_ = bins.of(store, clock)

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert content
        if identifier == first:
            bin_.move(identifier)
            bin_.restore(identifier)
        return b"invalid" if identifier == second else _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == len(
        rest
    )
    assert worker.read(first) is worker.read(second) is None
    assert all(worker.read(key) == _PDF for key in rest)
    restarted = gallery.Gallery(
        stores.store(data_directory), data_directory, clock
    )
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(restarted.run_once(prepared.render(render))) == 1
    render.assert_awaited_once_with(first, store.content(first))
    clock.time += datetime.timedelta(seconds=30)
    assert asyncio.run(restarted.run_once(prepared.render(render))) == 1
    assert restarted.read(second) == _PDF


@pytest.mark.parametrize("blocked", [False, True])
def test_cleanup(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    blocked: bool,
) -> None:
    """A partial write pauses dispatch only until cleanup succeeds."""
    first, second = _uploads(store, 2)
    worker = gallery.Gallery(store, data_directory)
    folder = data_directory / "gallery"
    stage = folder / "stage"
    calls = []

    async def partial(identifier: uuid.UUID, content: bytes) -> bytes:
        assert content
        calls.append(identifier)
        if identifier == first:
            stage.write_bytes(b"partial")
            raise OSError
        return _PDF

    unlink = os.unlink

    def remove(path: str, *, dir_fd: int | None = None) -> None:
        if blocked and path == "stage":
            raise PermissionError
        unlink(path, dir_fd=dir_fd)

    with mock.patch.object(os, "unlink", remove):
        assert asyncio.run(worker.run_once(prepared.render(partial))) == (
            0 if blocked else 1
        )
        assert calls == ([first] if blocked else [first, second])
        if blocked:
            assert asyncio.run(worker.run_once(prepared.render(partial))) == 0
            assert calls == [first]
    assert not list(folder.glob("*.lease"))
    render = mock.AsyncMock(return_value=_PDF)
    assert asyncio.run(worker.run_once(prepared.render(render))) == (
        2 if blocked else 1
    )
    assert worker.read(first) == worker.read(second) == _PDF


@pytest.mark.parametrize("result", [None, _PDF])
def test_backlog(
    store: template_store.TemplateStore,
    data_directory: pathlib.Path,
    result: bytes | None,
) -> None:
    """A pass accounts for the directory once regardless of backlog."""
    keys = _uploads(store, 33)
    worker = gallery.Gallery(store, data_directory)
    render = mock.AsyncMock(return_value=result)
    with mock.patch.object(os, "listdir", wraps=os.listdir) as listing:
        count = asyncio.run(worker.run_once(prepared.render(render)))
    assert count == (len(keys) if result else 0)
    assert not list((data_directory / "gallery").glob("*.lease"))
    assert listing.call_count <= 2
    if result is None:
        render.assert_awaited_once()
    else:
        with mock.patch.object(os, "unlink", wraps=os.unlink) as remove:
            assert asyncio.run(worker.run_once(prepared.render(render))) == 0
        remove.assert_not_called()


def test_requeue(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A reset reports its effect and cannot bypass the retry delays."""
    clock = bins.Clock()
    worker = gallery.Gallery(store, data_directory, clock)
    key = store.add(stores.template(stores.LETTER), stores.LETTER).id
    render = mock.AsyncMock(return_value=b"invalid")
    assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    assert worker.requeue(uuid.uuid4()) == "No active template"
    assert worker.requeue(key) == "No exhausted retries"
    assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    render.assert_awaited_once()
    for delay in [30, 300]:
        clock.time += datetime.timedelta(seconds=delay)
        assert asyncio.run(worker.run_once(prepared.render(render))) == 0
    assert worker.requeue(key) == "Reset exhausted retries"
    render.return_value = _PDF
    assert asyncio.run(worker.run_once(prepared.render(render))) == 1
    assert worker.requeue(key) == "No exhausted retries"
    assert worker.read(key) == _PDF


def test_failed_retirement(
    store: template_store.TemplateStore, data_directory: pathlib.Path
) -> None:
    """A move is refused if neither retirement operation succeeds."""
    template = store.add(stores.template(stores.LETTER), stores.LETTER)
    worker = gallery.Gallery(store, data_directory)
    bin_ = bins.of(store, bins.Clock())

    async def concurrent(identifier: uuid.UUID, content: bytes) -> bytes:
        assert identifier == template.id and content == stores.LETTER
        with (
            mock.patch.object(os, "replace", side_effect=PermissionError),
            mock.patch.object(os, "unlink", side_effect=PermissionError),
            pytest.raises(errors.StorageError),
        ):
            bin_.move(identifier)
        assert not bin_.entries()
        return _PDF

    assert asyncio.run(worker.run_once(prepared.render(concurrent))) == 1
    assert worker.read(template.id) == _PDF
