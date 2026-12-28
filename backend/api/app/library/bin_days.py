"""Counts the days of the recycle bin, and ends the stay of what had them all.

The app counts the dates that it sees, one at a time, and never compares two of
them. So a wrong clock or a long time switched off cannot empty the bin.
"""

from collections.abc import Callable
import datetime
import logging

from app.library import file_cleanup
from app.library.database import bin_operations

_LOGGER = logging.getLogger("uvicorn.error")
_KEPT_DAYS = 30


def days_left(counted_days: int) -> int:
    """Says how many more dates a template stays for.

    Args:
        counted_days: The dates that were counted since it was deleted.

    Returns:
        The number, where 0 means that the next date removes it.
    """
    return max(0, _KEPT_DAYS - counted_days)


class DayCount:
    """Counts the days of one library's recycle bin."""

    def __init__(
        self,
        database: bin_operations.Bin,
        cleanup: file_cleanup.FileCleanup,
        clock: Callable[[], datetime.datetime],
    ) -> None:
        """Sets what is counted.

        Args:
            database: The recycle bin.
            cleanup: Removes the files that nothing uses.
            clock: Gives the current time.
        """
        self._database = database
        self._cleanup = cleanup
        self._clock = clock

    def _today(self) -> datetime.date:
        return self._clock().astimezone(datetime.UTC).date()

    def run(self, stopping: Callable[[], bool] = lambda: False) -> None:
        """Counts today, removes what had 30 full days, and clears up files.

        The files of an earlier removal that failed are cleared up too.

        Args:
            stopping: True once the remaining files have to wait.

        Raises:
            StorageError: The day cannot be counted. Nothing was changed.
        """
        removed = self._database.count_day(self._today, _KEPT_DAYS)
        if removed:
            _LOGGER.info(
                "Removed %d templates from the recycle bin after %d days.",
                removed,
                _KEPT_DAYS,
            )
        self._cleanup.remove_all(stopping)
