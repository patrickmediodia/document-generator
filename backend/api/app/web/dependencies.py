"""Provides what path operations need, as `Annotated` dependencies.

A lifespan dependency is created once when an application starts and belongs
to that application alone.
"""

import asyncio
from collections.abc import AsyncIterator, Callable, Iterator
import contextlib
import datetime
import logging
import sys
from typing import Annotated

import fastapi

from app import config
from app.authentication import browser
from app.authentication import installation
from app.backup import leftovers
from app.library import bin_days
from app.library import file_folder
from app.library import gallery
from app.library import library_use
from app.library import recycle_bin
from app.library import template_library
from app.library import template_store
from app.library.database import bin_operations
from app.library.database import values
from app.library.database.sqlite import adapter as sqlite_adapter
from app.processing import checking
from app.processing import document_maker
from app.processing import hourly
from app.processing import upload_queue
from app.processing import work_queue
from app.processing.pdf import converters
from app.processing.pdf import previews
from app.word.isolation import limits


def get_settings() -> config.Settings:
    """Reads the settings at startup.

    Returns:
        The settings.
    """
    return config.read_settings()


SettingsDep = Annotated[
    config.Settings, fastapi.Depends(get_settings, scope="lifespan")
]


def get_library_limit() -> int:
    """Reads at startup how much the library may hold.

    Returns:
        The limit in bytes.
    """
    return config.read_library_limit()


LibraryLimitDep = Annotated[
    int, fastapi.Depends(get_library_limit, scope="lifespan")
]


def get_store(
    settings: SettingsDep, limit_bytes: LibraryLimitDep
) -> template_store.TemplateStore:
    """Opens the template store.

    Returns:
        The store, with its library ready.
    """
    directory = settings.data_directory
    store = template_store.TemplateStore(
        sqlite_adapter.database(directory),
        file_folder.FileFolder(directory),
        limit_bytes,
    )
    store.prepare()
    return store


def use_store(
    settings: SettingsDep, limit_bytes: LibraryLimitDep
) -> Iterator[template_store.TemplateStore]:
    """Opens the template store at startup, for as long as the app runs.

    Yields:
        The store. Its library cannot be restored meanwhile.
    """
    with library_use.shared(settings.data_directory):
        leftovers.remove(settings.data_directory)
        yield get_store(settings, limit_bytes)


StoreDep = Annotated[
    template_store.TemplateStore,
    fastapi.Depends(use_store, scope="lifespan"),
]


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


async def get_clock() -> Callable[[], datetime.datetime]:
    """Gives the source of the current time.

    A plain function would be run in a thread, and each filling would wait for
    it before taking its place in the work queue.

    Returns:
        A function that returns the time in UTC.
    """
    return _utc_now


ClockDep = Annotated[
    Callable[[], datetime.datetime], fastapi.Depends(get_clock)
]
# The same clock, for what starts with the app.
LifespanClockDep = Annotated[
    Callable[[], datetime.datetime],
    fastapi.Depends(get_clock, scope="lifespan"),
]


async def get_account(request: fastapi.Request) -> values.Account | None:
    """Returns the account checked before reading this request, if enabled."""
    site = installation.active(request)
    return browser.account(site, request.state.session) if site else None


AccountDep = Annotated[values.Account | None, fastapi.Depends(get_account)]


async def use_recycle_bin(
    store: StoreDep, clock: LifespanClockDep
) -> AsyncIterator[recycle_bin.RecycleBin]:
    """Opens the recycle bin at startup, and counts its days every hour.

    Yields:
        The recycle bin. No day is counted after the block that uses it.
    """
    database = bin_operations.Bin(store.database)
    count = bin_days.DayCount(database, store.cleanup, clock)
    async with hourly.Hourly(
        count.run,
        "The recycle bin's days could not be counted, and are counted in an"
        " hour",
    ):
        yield recycle_bin.RecycleBin(database, store.cleanup, clock)


RecycleBinDep = Annotated[
    recycle_bin.RecycleBin,
    fastapi.Depends(use_recycle_bin, scope="lifespan"),
]


async def get_upload_queue() -> upload_queue.UploadQueue:
    """Creates the queue of uploads at startup.

    Returns:
        The queue.
    """
    return upload_queue.create()


UploadQueueDep = Annotated[
    upload_queue.UploadQueue,
    fastapi.Depends(get_upload_queue, scope="lifespan"),
]


async def get_preview_transfers(
    settings: SettingsDep,
) -> asyncio.BoundedSemaphore:
    """Returns the installation's shared limit for stored preview sends."""
    return asyncio.BoundedSemaphore(settings.preview_transfers)


PreviewTransfers = Annotated[
    asyncio.BoundedSemaphore,
    fastapi.Depends(get_preview_transfers, scope="lifespan"),
]


async def get_document_queue(settings: SettingsDep) -> work_queue.WorkQueue:
    """Creates the queue of documents at startup.

    Returns:
        The queue.
    """
    return document_maker.create_queue(settings)


DocumentQueueDep = Annotated[
    work_queue.WorkQueue,
    fastapi.Depends(get_document_queue, scope="lifespan"),
]


def get_check_command() -> tuple[str, ...]:
    """Gives the program that checks a document.

    Returns:
        The program and its arguments.
    """
    return checking.CHECK_COMMAND


CheckCommandDep = Annotated[
    tuple[str, ...], fastapi.Depends(get_check_command, scope="lifespan")
]


async def get_document_programs(
    command: CheckCommandDep,
) -> AsyncIterator[checking.DocumentPrograms]:
    """Prepares the programs that check and fill documents, at startup.

    Yields:
        The programs, which have checked and filled a sample document.
    """
    if sys.platform == "linux":
        # A check runs as the same user, and must not read the app's memory.
        limits.forbid_dumps()
    else:
        logging.getLogger("uvicorn.error").warning(
            "Outside Linux, a document check has its own process and a time "
            "limit only."
        )
    programs = checking.DocumentPrograms(command)
    await programs.verify()
    yield programs


DocumentProgramsDep = Annotated[
    checking.DocumentPrograms,
    fastapi.Depends(get_document_programs, scope="lifespan"),
]


async def get_library(
    store: StoreDep,
    programs: DocumentProgramsDep,
    clock: ClockDep,
    account: AccountDep,
) -> template_library.TemplateLibrary:
    """Puts together the template library for one request.

    Returns:
        The library.
    """
    return template_library.TemplateLibrary(store, programs, clock, account)


LibraryDep = Annotated[
    template_library.TemplateLibrary, fastapi.Depends(get_library)
]


async def get_document_maker(
    request: fastapi.Request,
    library: LibraryDep,
    programs: DocumentProgramsDep,
    queue: DocumentQueueDep,
) -> document_maker.DocumentMaker:
    """Puts together what makes documents for one request.

    Returns:
        The maker.
    """
    return document_maker.DocumentMaker(
        library, programs, queue, request.state.fill_place
    )


DocumentMakerDep = Annotated[
    document_maker.DocumentMaker, fastapi.Depends(get_document_maker)
]


async def get_gallery(
    settings: SettingsDep, store: StoreDep, clock: LifespanClockDep
) -> gallery.Gallery:
    """Returns the gallery shared by preparation and preview requests."""
    return gallery.Gallery(store, settings.data_directory, clock)


GalleryDep = Annotated[
    gallery.Gallery, fastapi.Depends(get_gallery, scope="lifespan")
]


async def get_converters(
    settings: SettingsDep,
    worker: GalleryDep,
    programs: DocumentProgramsDep,
    queue: DocumentQueueDep,
) -> AsyncIterator[converters.Converters]:
    """Listens for converters from startup to shutdown.

    Yields:
        The converters, which the app does not wait for.
    """
    async with converters.Converters(settings.converter_folders) as running:
        renderer = previews.Renderer(programs, queue, running)
        task = asyncio.create_task(
            worker.run(
                renderer.render, lambda: running.available, renderer.spare
            )
        )
        try:
            yield running
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


ConvertersDep = Annotated[
    converters.Converters,
    fastapi.Depends(get_converters, scope="lifespan"),
]
