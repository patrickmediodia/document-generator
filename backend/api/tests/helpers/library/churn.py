"""Adds, reads and deletes the same few files from several threads, for a while.

Run as `churn.py DIRECTORY SECONDS`. It prints how many templates it added. It
fails on bytes that are not the file's, and on any error but a locked library,
which this much use of one library can cause.
"""

from concurrent import futures
import contextlib
import itertools
import pathlib
import sys
import time

import bins
import stores

from app import errors
from app.library import template_store
from app.library.database import sqlite

_FILES = [bytes([number]) * 20_000 for number in range(3)]
_THREADS = 4


def was_locked(error: errors.StorageError) -> bool:
    """Tells a change that gave up waiting for the others.

    Returns:
        True if that is why it failed.
    """
    reason = str(error)
    return reason == "database is locked" or reason.startswith("Another copy")


def _use_one(store: template_store.TemplateStore, number: int) -> bool:
    content = _FILES[number % len(_FILES)]
    template = stores.template(content)
    identifier = store.add(template, content).id
    found = store.content(identifier)
    assert isinstance(found, sqlite.Binned) or found in (None, content)
    if number % 3:
        bins.remove(store, identifier)
    else:
        with contextlib.suppress(errors.RefusedError):
            bins.of(store).move(identifier)
            bins.of(store).restore(identifier)
    return identifier == template.id


def _use(store: template_store.TemplateStore, end: float) -> int:
    added = 0
    for number in itertools.count():
        if time.monotonic() > end:
            break
        try:
            added += _use_one(store, number)
        except errors.StorageError as error:
            if not was_locked(error):
                raise
    return added


def start(store: template_store.TemplateStore) -> None:
    """Starts a copy of the app, unless the library is locked too long.

    Raises:
        StorageError: The start failed for another reason.
    """
    try:
        store.prepare()
    except errors.StorageError as error:
        if not was_locked(error):
            raise


def main() -> None:
    """Runs the threads on the library that the command line names."""
    directory, seconds = sys.argv[1:]
    store = stores.store(pathlib.Path(directory))
    start(store)
    end = time.monotonic() + float(seconds)
    with futures.ThreadPoolExecutor(_THREADS) as pool:
        running = [pool.submit(_use, store, end) for _ in range(_THREADS)]
        added = sum(each.result() for each in running)
    sys.stdout.write(f"{added}\n")


if __name__ == "__main__":
    main()
