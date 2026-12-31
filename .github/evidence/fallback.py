"""Check lease retirement on copies of the stopped three-upload library."""

import asyncio
import datetime
import os
import pathlib
import shutil
import tempfile
import uuid
from unittest import mock

from app import config
from app.library import gallery, recycle_bin
from app.library.database import bin_operations
from app.web import dependencies


def check(root: pathlib.Path, detached: bool, attempts: int) -> None:
    data = root / "library"
    shutil.copytree("/data", data)
    folder = data / "gallery"
    good, failed, moving = sorted(folder.glob("*.pdf"))
    now = datetime.datetime.now(datetime.UTC)

    def worker() -> gallery.Gallery:
        store = dependencies.template_store.TemplateStore(
            dependencies.sqlite_adapter.database(data),
            dependencies.file_folder.FileFolder(data),
            config.read_library_limit(),
        )
        return gallery.Gallery(store, data, lambda: now)

    first = worker()
    bin_ = recycle_bin.RecycleBin(
        bin_operations.Bin(first.store.database),
        first.store.cleanup,
        lambda: now,
    )
    ready = uuid.UUID(good.stem)
    blank = first.read(ready)
    late = first.read(uuid.UUID(moving.stem))
    assert blank and late
    failed.unlink()
    invalid = mock.AsyncMock(return_value=b"invalid")
    for seconds in [0, 30, 300][:attempts]:
        now += datetime.timedelta(seconds=seconds)
        assert asyncio.run(first.run_once(invalid)) == 0
    assert invalid.await_count == attempts
    saved = failed.read_bytes()
    moving.unlink()

    async def revoke(key: uuid.UUID, _: bytes) -> bytes:
        assert str(key) == moving.stem
        if detached:
            folder.rename(root / "offline")
            bin_.move(key)
            (root / "offline").rename(folder)
        else:
            with mock.patch.object(
                os, "replace", side_effect=PermissionError
            ) as blocked:
                bin_.move(key)
                blocked.assert_called_once()
        bin_.restore(key)
        return late

    assert asyncio.run(first.run_once(revoke)) == 0
    assert not moving.exists()
    restarted = worker()
    repair = mock.AsyncMock(return_value=late)
    assert asyncio.run(restarted.run_once(repair)) == 1
    repair.assert_awaited_once_with(
        uuid.UUID(moving.stem), first.store.content(uuid.UUID(moving.stem))
    )
    assert restarted.read(ready) == blank and failed.read_bytes() == saved
    if attempts < 3:
        now += datetime.timedelta(seconds=30 if attempts == 1 else 300)
        assert asyncio.run(restarted.run_once(invalid)) == 0
        assert invalid.await_count == attempts + 1
    else:
        now += datetime.timedelta(days=1)
        assert asyncio.run(restarted.run_once(invalid)) == 0
        assert invalid.await_count == attempts
        assert (
            restarted.requeue(uuid.UUID(failed.stem))
            == "Reset exhausted retries"
        )
    print("lease fallback passed, detached", detached, "attempts", attempts)


for offline in (False, True):
    for count in (1, 2, 3):
        with tempfile.TemporaryDirectory(dir="/run/converter-4") as path:
            check(pathlib.Path(path), offline, count)
