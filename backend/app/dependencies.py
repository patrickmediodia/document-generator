"""Provides what path operations need, as `Annotated` dependencies.

A lifespan dependency is created once when an application starts and belongs
to that application alone.
"""

from collections.abc import AsyncIterator, Callable
import datetime
import logging
import sys
from typing import Annotated

import fastapi

from app import checking
from app import config
from app import document_maker
from app import template_library
from app import upload_queue
from app.database import sqlite
from app.word import limits


def get_settings() -> config.Settings:
    """Reads the settings at startup.

    Returns:
        The settings.
    """
    return config.read_settings()


SettingsDep = Annotated[
    config.Settings, fastapi.Depends(get_settings, scope="lifespan")
]


def get_store(settings: SettingsDep) -> sqlite.TemplateStore:
    """Opens the template store at startup.

    Returns:
        The store, with its directory and table ready.
    """
    store = sqlite.TemplateStore(settings.data_directory)
    store.prepare()
    return store


StoreDep = Annotated[
    sqlite.TemplateStore, fastapi.Depends(get_store, scope="lifespan")
]


async def get_upload_queue() -> upload_queue.UploadQueue:
    """Creates the queue of uploads at startup.

    Returns:
        The queue.
    """
    return upload_queue.UploadQueue()


UploadQueueDep = Annotated[
    upload_queue.UploadQueue,
    fastapi.Depends(get_upload_queue, scope="lifespan"),
]


def get_checker_command() -> tuple[str, ...]:
    """Gives the program that checks a document.

    Returns:
        The program and its arguments.
    """
    return checking.COMMAND


CheckerCommandDep = Annotated[
    tuple[str, ...], fastapi.Depends(get_checker_command, scope="lifespan")
]


async def get_checker(
    command: CheckerCommandDep,
) -> AsyncIterator[checking.Checker]:
    """Prepares document checking at startup.

    Yields:
        The checker, which has checked a sample document.
    """
    if sys.platform == "linux":
        # A check runs as the same user, and must not read the app's memory.
        limits.forbid_dumps()
    else:
        logging.getLogger("uvicorn.error").warning(
            "Outside Linux, a document check has its own process and a time "
            "limit only."
        )
    checker = checking.Checker(command)
    await checker.verify()
    yield checker


CheckerDep = Annotated[
    checking.Checker, fastapi.Depends(get_checker, scope="lifespan")
]


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def get_clock() -> Callable[[], datetime.datetime]:
    """Gives the source of the current time.

    Returns:
        A function that returns the time in UTC.
    """
    return _utc_now


ClockDep = Annotated[
    Callable[[], datetime.datetime], fastapi.Depends(get_clock)
]


async def get_library(
    store: StoreDep, checker: CheckerDep, clock: ClockDep
) -> template_library.TemplateLibrary:
    """Puts together the template library for one request.

    Returns:
        The library.
    """
    return template_library.TemplateLibrary(store, checker, clock)


LibraryDep = Annotated[
    template_library.TemplateLibrary, fastapi.Depends(get_library)
]


async def get_document_maker(
    library: LibraryDep, checker: CheckerDep, queue: UploadQueueDep
) -> document_maker.DocumentMaker:
    """Puts together what makes documents for one request.

    Returns:
        The maker.
    """
    return document_maker.DocumentMaker(library, checker, queue)


DocumentMakerDep = Annotated[
    document_maker.DocumentMaker, fastapi.Depends(get_document_maker)
]
