"""Puts templates in the recycle bin of a test library, and counts its days."""

from collections.abc import Callable
import datetime
import pathlib
import uuid

import stores

from app import errors
from app.library import bin_days
from app.library import recycle_bin
from app.library import template_store
from app.library.database import bin_operations

START = datetime.datetime(2026, 12, 1, 12, tzinfo=datetime.UTC)


class Clock:
    """A clock that a test sets."""

    def __init__(self, time: datetime.datetime = START) -> None:
        """Starts at a time."""
        self.time = time

    def __call__(self) -> datetime.datetime:
        """Gives the time.

        Returns:
            What the test set last.
        """
        return self.time

    def pass_days(self, days: int) -> None:
        """Moves the clock forward."""
        self.time += datetime.timedelta(days=days)


def of(
    store: template_store.TemplateStore, clock: Clock | None = None
) -> recycle_bin.RecycleBin:
    """Opens the recycle bin of a store, as the application does.

    Returns:
        The recycle bin.
    """
    return recycle_bin.RecycleBin(
        bin_operations.Bin(store.database), store.cleanup, clock or Clock()
    )


def day_count(
    directory: pathlib.Path, clock: Callable[[], datetime.datetime]
) -> bin_days.DayCount:
    """Makes what counts the days of a library's recycle bin.

    Returns:
        The count.
    """
    store = stores.store(directory)
    return bin_days.DayCount(
        bin_operations.Bin(store.database), store.cleanup, clock
    )


def remove(store: template_store.TemplateStore, identifier: uuid.UUID) -> bool:
    """Moves a template to the recycle bin and deletes it for good.

    Returns:
        True if there was one with this ID.
    """
    bin_of_store = of(store)
    try:
        bin_of_store.move(identifier)
        bin_of_store.delete_for_good(identifier)
    except errors.RefusedError:
        return False
    return True
