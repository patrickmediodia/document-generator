"""Lets the writes of one process fail, as a full or broken disk does."""

from collections.abc import Callable
import errno
import os
import pathlib
import shutil
import sqlite3

import pytest

# What SQLite reports for each error of the system.
_SQLITE_CODES = {
    errno.ENOSPC: sqlite3.SQLITE_FULL,
    errno.EIO: sqlite3.SQLITE_IOERR,
}


class FailingDisk:
    """Counts each step that writes or removes, and fails from one of them.

    Attributes:
        failed: Whether the step was reached.
    """

    def __init__(
        self,
        patch: pytest.MonkeyPatch,
        step: int,
        error: int,
        *,
        stays: bool,
    ) -> None:
        """Arms the disk.

        Args:
            patch: Undoes the arming.
            step: The step that fails, counted from 1.
            error: The system's number for what goes wrong.
            stays: True if every later write fails too, while removing works,
                as on a full disk. False if only the one step fails.
        """
        self.failed = False
        self._steps = 0
        self._step = step
        self._error = error
        self._stays = stays
        self._patch = patch
        for owner, name in (
            (os, "fsync"),
            (shutil, "copyfileobj"),
            (pathlib.Path, "chmod"),
            (pathlib.Path, "replace"),
            (pathlib.Path, "unlink"),
        ):
            self._arm(owner, name, removes=name == "unlink")
        self._arm_open()
        self._arm_connect()

    def _fails(self, *, removes: bool) -> bool:
        self._steps += 1
        if self._steps == self._step:
            self.failed = True
            return True
        return self._stays and self.failed and not removes

    def _failure(self) -> OSError:
        return OSError(self._error, os.strerror(self._error))

    def _arm(self, owner: object, name: str, *, removes: bool = False) -> None:
        real: Callable[..., object] = getattr(owner, name)

        def failing(*args: object, **kwargs: object) -> object:
            if self._fails(removes=removes):
                raise self._failure()
            return real(*args, **kwargs)

        self._patch.setattr(owner, name, failing)

    def _arm_open(self) -> None:
        real = os.open

        def failing(
            path: str | pathlib.Path, flags: int, mode: int = 0o777
        ) -> int:
            if flags & os.O_CREAT and self._fails(removes=False):
                raise self._failure()
            return real(path, flags, mode)

        self._patch.setattr(os, "open", failing)

    def _arm_connect(self) -> None:
        real: Callable[..., sqlite3.Connection] = sqlite3.connect

        def failing(*args: object, **kwargs: object) -> sqlite3.Connection:
            if args[0] != ":memory:" and self._fails(removes=False):
                error = sqlite3.OperationalError(os.strerror(self._error))
                error.sqlite_errorcode = _SQLITE_CODES[self._error]
                raise error
            return real(*args, **kwargs)

        self._patch.setattr(sqlite3, "connect", failing)
