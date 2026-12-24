"""Provides what path operations need, as `Annotated` dependencies.

A lifespan dependency is created once when an application starts and belongs
to that application alone.
"""

from collections.abc import AsyncIterator, Callable
import datetime
import logging
import re
import sys
from typing import Annotated
import urllib.parse

import fastapi

from app import api_models
from app import checking
from app import config
from app import errors
from app import storage
from app import template_library
from app import upload_queue
from app.word import limits

_LOCAL_HOST = re.compile(
    r"(localhost|127\.0\.0\.1|\[::1\])(:\d+)?", re.IGNORECASE
)


def get_settings() -> config.Settings:
    """Reads the settings at startup.

    Returns:
        The settings.
    """
    return config.read_settings()


SettingsDep = Annotated[
    config.Settings, fastapi.Depends(get_settings, scope="lifespan")
]


def get_store(settings: SettingsDep) -> storage.TemplateStore:
    """Opens the template store at startup.

    Returns:
        The store, with its directory and table ready.
    """
    store = storage.TemplateStore(settings.data_directory)
    store.prepare()
    return store


StoreDep = Annotated[
    storage.TemplateStore, fastapi.Depends(get_store, scope="lifespan")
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
    """Prepares document checking at startup and stops it at shutdown.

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
    try:
        yield checker
    finally:
        checker.stop()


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


def _from_this_computer(request: fastapi.Request) -> bool:
    host = request.headers.get("host", "")
    # A foreign name that resolves to this machine is not a local host.
    if not _LOCAL_HOST.fullmatch(host):
        return False
    if request.method == "GET":
        return True
    # Sec-Fetch-Site comes first: the development proxy changes Host but not
    # Origin, so comparing those two would refuse the app's own pages.
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site == "same-origin"
    origin = request.headers.get("origin")
    if origin is None:
        # Not a current browser. The content type of an upload and the DELETE
        # method still make an older browser ask for permission first.
        return True
    return urllib.parse.urlsplit(origin).netloc.lower() == host.lower()


def require_local_source(request: fastapi.Request) -> None:
    """Rejects requests from other hosts and websites.

    Args:
        request: The request, whose body is left unread.

    Raises:
        errors.RefusedError: The request is not allowed.
    """
    if not _from_this_computer(request):
        raise errors.RefusedError(
            api_models.ErrorCode.REQUEST_NOT_ALLOWED,
            "This request did not come from the app on this computer. Open the "
            "app at localhost and try again.",
        )
