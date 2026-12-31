"""Prepares blank gallery PDFs from committed uploads."""

import asyncio
from collections.abc import Awaitable, Callable
import contextlib
import datetime
import fcntl
import hashlib
import os
import pathlib
import typing
import uuid

from app import errors
from app.library import gallery_files
from app.library import gallery_generation
from app.library import library_use
from app.library import template_store
from app.library.database import gallery_queue

type Spare = Callable[[uuid.UUID], bool]
type Render = Callable[[uuid.UUID, bytes], Awaitable[bytes | None]]


async def _disk[R, **P](
    work: Callable[P, R], *args: P.args, **kwargs: P.kwargs
) -> R:
    # The worker must finish using the folder before cancellation closes it.
    task = asyncio.create_task(asyncio.to_thread(work, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


class _Lease(typing.NamedTuple):
    """One generation of one upload, held for a single render."""

    version: gallery_queue.Version
    generation: bytes
    attempts: int
    token: bytes


class Gallery:
    """Prepares a library's gallery."""

    def __init__(
        self,
        store: template_store.TemplateStore,
        directory: pathlib.Path,
        clock: Callable[[], datetime.datetime] = lambda: datetime.datetime.now(
            datetime.UTC
        ),
    ) -> None:
        """Uses the original store and its private data directory."""
        self.store = store
        self.directory = directory
        self.clock = clock

    async def run(
        self,
        render: Render,
        available: Callable[[], bool] = lambda: True,
        spare: Spare = lambda _: True,
    ) -> None:
        """Reconciles at startup, after commits and every 30 seconds."""
        wake = asyncio.Event()
        loop = asyncio.get_running_loop()

        def notify() -> None:
            if not loop.is_closed():
                loop.call_soon_threadsafe(wake.set)

        previous = self.store.on_commit
        self.store.on_commit = notify
        try:
            while True:
                wake.clear()
                await self.run_once(render if available() else None, spare)
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(wake.wait(), 30)
        finally:
            self.store.on_commit = previous

    async def run_once(
        self, render: Render | None, spare: Spare = lambda _: True
    ) -> int:
        """Reconciles committed versions while holding the installation slot.

        Returns:
            Number of published PDFs.
        """
        try:
            with (
                library_use.shared(self.directory),
                gallery_files.opened(self.directory, create=True) as folder,
            ):
                fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
                await _disk(
                    gallery_files.sweep,
                    folder,
                    self.store.database,
                    self.directory,
                )
                if render is None:
                    return 0
                await _disk(
                    gallery_generation.generation, self.directory, create=True
                )
                budget = await _disk(gallery_files.Budget, folder)
                if not await _disk(budget.room):
                    return 0
                return await self._scan(budget, render, spare)
        except OSError, errors.StorageError, errors.LockedError:
            return 0

    async def _scan(
        self, budget: gallery_files.Budget, render: Render, spare: Spare
    ) -> int:
        count = 0
        after = b""
        while page := await _disk(
            gallery_queue.batch, self.store.database, after
        ):
            after, batch = page
            for version in batch:
                if not spare(version.identifier):
                    continue
                try:
                    published = await self._prepare(budget, version, render)
                except OSError, errors.StorageError:
                    return count
                if published is None:
                    return count
                count += published
        return count

    def _claim(
        self, budget: gallery_files.Budget, version: gallery_queue.Version
    ) -> _Lease | None:
        folder = budget.folder
        if not budget.room():
            return None
        generation = gallery_generation.generation(self.directory)
        state = gallery_files.read(folder, generation, version)
        if isinstance(state, bytes):
            return None
        if state and (
            state.attempts >= 3 or state.due > self.clock().timestamp()
        ):
            return None
        key = version.identifier
        with self.store.database.writing() as session:
            if gallery_queue.current(session, key) != version:
                return None
            token = gallery_generation.lease_token(self.directory, create=True)
            gallery_files.claim(folder, key)
        return _Lease(
            version, generation, state.attempts if state else 0, token
        )

    async def _prepare(
        self,
        budget: gallery_files.Budget,
        version: gallery_queue.Version,
        render: Render,
    ) -> bool | None:
        skipped = False
        try:
            with contextlib.suppress(OSError, errors.StorageError):
                lease = await _disk(self._claim, budget, version)
                if lease:
                    return await self._render(budget, lease, render)
                skipped = True
            return False
        finally:
            if not skipped:
                await _disk(
                    gallery_files.release, budget.folder, version.identifier
                )

    async def _render(
        self, budget: gallery_files.Budget, lease: _Lease, render: Render
    ) -> bool | None:
        key = lease.version.identifier
        content = await _disk(self.store.content, key)
        if not isinstance(content, bytes):
            return False
        try:
            pdf = await render(key, content)
        except errors.RefusedError:
            pdf = b""
        if pdf is None:
            return None
        return await _disk(self._finish, budget, lease, pdf)

    def _finish(
        self,
        budget: gallery_files.Budget,
        lease: _Lease,
        pdf: bytes,
    ) -> bool:
        version, generation, attempts, token = lease
        key = version.identifier
        folder = budget.folder
        if not budget.room() or not self._intact(version):
            return False
        result: bytes | gallery_files.Failure = pdf
        if not gallery_files.valid(pdf):
            due = self.clock().timestamp() + (30 if not attempts else 300)
            result = gallery_files.Failure(attempts + 1, due)
        gallery_files.stage(folder, generation, version, result)
        budget.charge()
        with self.store.database.writing() as session:
            if gallery_queue.current(session, key) != version:
                return False
            if generation != gallery_generation.generation(self.directory):
                return False
            if token != gallery_generation.lease_token(self.directory):
                return False
            os.unlink(f"{key}.lease", dir_fd=folder)
            gallery_files.publish(folder, version)
            return isinstance(result, bytes)

    def _intact(self, version: gallery_queue.Version) -> bool:
        try:
            content = self.store.content(version.identifier)
        except errors.DamagedFileError:
            return False
        return (
            isinstance(content, bytes)
            and hashlib.sha256(content).hexdigest() == version.sha256
        )

    def read(self, identifier: uuid.UUID) -> bytes | None:
        """Checks an active template without scheduling preparation.

        Returns:
            A verified blank PDF or None.
        """
        with self.store.database.reading() as session:
            version = gallery_queue.current(session, identifier)
        if version is None or not self._intact(version):
            return None
        with self.store.database.writing() as session:
            if version != gallery_queue.current(session, identifier):
                return None
            try:
                with gallery_files.opened(self.directory) as folder:
                    result = gallery_files.read(
                        folder,
                        gallery_generation.generation(self.directory),
                        version,
                    )
                    return result if isinstance(result, bytes) else None
            except OSError:
                return None

    def requeue(self, identifier: uuid.UUID) -> str:
        """Allows another attempt after exhaustion.

        Returns:
            A non-sensitive description of the reset or why nothing changed.
        """
        with self.store.database.writing() as session:
            version = gallery_queue.current(session, identifier)
            if version is None:
                return "No active template"
            with (
                contextlib.suppress(FileNotFoundError),
                gallery_files.opened(self.directory) as folder,
            ):
                state = gallery_files.read(
                    folder,
                    gallery_generation.generation(self.directory),
                    version,
                )
                if (
                    isinstance(state, gallery_files.Failure)
                    and state.attempts >= 3
                ):
                    os.unlink(f"{identifier}.pdf", dir_fd=folder)
                    os.fsync(folder)
                    return "Reset exhausted retries"
        return "No exhausted retries"
