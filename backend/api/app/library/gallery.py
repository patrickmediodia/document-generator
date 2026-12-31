"""Prepares blank gallery previews from committed uploads."""

import asyncio
from collections.abc import Awaitable, Callable
import contextlib
import datetime
import fcntl
import os
import pathlib
import typing
import uuid

from app import errors
from app.library import gallery_files
from app.library import gallery_generation
from app.library import gallery_reader
from app.library import library_use
from app.library import template_store
from app.library.database import gallery_queue

type Publish = Callable[[bytes], Awaitable[bool]]
type Render = Callable[
    [uuid.UUID, bytes, Publish | None], Awaitable[bytes | None]
]

_MAX_ATTEMPTS = 3


class Spare(typing.Protocol):
    """Checks idle capacity before reading a source."""

    def __call__(
        self, identifier: uuid.UUID, /, *, picture: bool = False
    ) -> bool:
        """Returns whether this export can start."""
        ...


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
    token: bytes
    output: gallery_files.Output
    attempts: int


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
        self.reader = gallery_reader.Reader(store, directory, self._blocked)

    async def run(
        self,
        render: Render,
        available: Callable[[], bool] = lambda: True,
        spare: Spare | None = None,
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
        self, render: Render | None, spare: Spare | None = None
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
                if not await _disk(budget.room, gallery_files.Output.PNG):
                    return 0
                try:
                    return await self._scan(budget, render, spare)
                finally:
                    self.reader.queued = ()
        except OSError, errors.StorageError, errors.LockedError:
            return 0

    async def _scan(
        self, budget: gallery_files.Budget, render: Render, spare: Spare | None
    ) -> int:
        count = 0
        after = b""
        while page := await _disk(
            gallery_queue.batch, self.store.database, after
        ):
            after, batch = page
            for index, version in enumerate(batch):
                self.reader.queued = tuple(batch[index:])
                if spare and not spare(version.identifier):
                    continue
                try:
                    published = await self._prepare(
                        budget, version, render, spare
                    )
                except OSError, errors.StorageError:
                    return count
                if published is None:
                    return count
                count += published
            self.reader.queued = ()
        return count

    def _blocked(self, state: gallery_files.Failure) -> bool:
        return (
            state.attempts >= _MAX_ATTEMPTS
            or state.due > self.clock().timestamp()
        )

    def _next(
        self,
        budget: gallery_files.Budget,
        version: gallery_queue.Version,
        generation: bytes,
        *,
        pdf_ready: bool = False,
    ) -> tuple[gallery_files.Output, int] | None:
        for output in (gallery_files.Output.PDF, gallery_files.Output.PNG):
            if pdf_ready and output is gallery_files.Output.PDF:
                continue
            state = gallery_files.read(
                budget.folder, generation, version, output
            )
            if isinstance(state, bytes):
                continue
            if state and self._blocked(state):
                return None
            if not budget.room(output):
                return None
            return output, state.attempts if state else 0
        return None

    def _claim(
        self,
        budget: gallery_files.Budget,
        version: gallery_queue.Version,
        *,
        pictures: bool,
    ) -> _Lease | None:
        generation = gallery_generation.generation(self.directory)
        pending = self._next(budget, version, generation)
        if pending is None or (
            pending[0] is gallery_files.Output.PNG and not pictures
        ):
            return None
        key = version.identifier
        with self.store.database.writing() as session:
            if gallery_queue.current(session, key) != version:
                return None
            token = gallery_generation.lease_token(self.directory, create=True)
            gallery_files.claim(budget.folder, key)
        return _Lease(version, generation, token, *pending)

    async def _prepare(
        self,
        budget: gallery_files.Budget,
        version: gallery_queue.Version,
        render: Render,
        spare: Spare | None,
    ) -> bool | None:
        skipped = False
        try:
            with contextlib.suppress(OSError, errors.StorageError):
                lease = await _disk(
                    self._claim,
                    budget,
                    version,
                    pictures=spare is None
                    or spare(version.identifier, picture=True),
                )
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
        picture = lease if lease.output is gallery_files.Output.PNG else None
        pdf_published: bool | None = False if picture else None

        def install(pdf: bytes) -> bool:
            nonlocal pdf_published, picture
            pdf_published = self._finish(budget, lease, pdf)
            pending = pdf_published and self._next(
                budget, lease.version, lease.generation, pdf_ready=True
            )
            if pending:
                output, attempts = pending
                picture = lease._replace(output=output, attempts=attempts)
            return picture is not None

        async def publish(pdf: bytes) -> bool:
            return await _disk(install, pdf)

        try:
            image = await render(key, content, None if picture else publish)
        except errors.RefusedError:
            if pdf_published is None:
                return await _disk(self._finish, budget, lease, b"")
            image = b""
        if picture and image is not None:
            with contextlib.suppress(OSError, errors.StorageError):
                await _disk(self._finish, budget, picture, image)
        return pdf_published

    def _finish(
        self,
        budget: gallery_files.Budget,
        lease: _Lease,
        data: bytes,
    ) -> bool:
        version, generation, token, output, attempts = lease
        key = version.identifier
        folder = budget.folder
        if not budget.room(output) or not self.reader.intact(version):
            return False
        result: bytes | gallery_files.Failure = data
        if not output.valid(data):
            due = self.clock().timestamp() + (30 if not attempts else 300)
            result = gallery_files.Failure(attempts + 1, due)
        gallery_files.stage(folder, generation, version, output, result)
        budget.charge()
        with self.store.database.writing() as session:
            if gallery_queue.current(session, key) != version:
                return False
            if generation != gallery_generation.generation(self.directory):
                return False
            if token != gallery_generation.lease_token(self.directory):
                return False
            os.stat(f"{key}.lease", dir_fd=folder, follow_symlinks=False)
            gallery_files.publish(folder, version, output)
            return isinstance(result, bytes)

    def read(self, identifier: uuid.UUID) -> bytes | None:
        """Checks an active template without scheduling preparation.

        Returns:
            A verified blank PDF or None.
        """
        try:
            return self.reader.pin(identifier).content
        except errors.RefusedError:
            return None

    def requeue(self, identifier: uuid.UUID, *, picture: bool = False) -> str:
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
                output = (
                    gallery_files.Output.PNG
                    if picture
                    else gallery_files.Output.PDF
                )
                state = gallery_files.read(
                    folder,
                    gallery_generation.generation(self.directory),
                    version,
                    output,
                )
                if (
                    isinstance(state, gallery_files.Failure)
                    and state.attempts >= _MAX_ATTEMPTS
                ):
                    os.unlink(f"{identifier}.{output}", dir_fd=folder)
                    os.fsync(folder)
                    return "Reset exhausted retries"
        return "No exhausted retries"
