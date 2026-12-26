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


def _creates(args: tuple[object, ...]) -> bool:
    flags = args[1]
    return isinstance(flags, int) and bool(flags & os.O_CREAT)


def _opens_a_file(args: tuple[object, ...]) -> bool:
    return args[0] != ":memory:"


def _refusing[**Parameters, Result](
    real: Callable[Parameters, Result],
    refused: Callable[[str], bool],
    code: int,
) -> Callable[Parameters, Result]:
    def refusing(*args: Parameters.args, **kwargs: Parameters.kwargs) -> Result:
        if refused(str(args[0])):
            error = sqlite3.OperationalError("SQLite refuses")
            error.sqlite_errorcode = code
            raise error
        return real(*args, **kwargs)

    return refusing


def fail_to_read(patch: pytest.MonkeyPatch, database: pathlib.Path) -> None:
    """Lets SQLite fail on one database with an input/output error."""
    start = f"{database.as_uri()}?"
    refusing = _refusing(
        sqlite3.connect,
        lambda name: name.startswith(start),
        sqlite3.SQLITE_IOERR,
    )
    patch.setattr(sqlite3, "connect", refusing)


def fill_for_database(patch: pytest.MonkeyPatch, name: str) -> None:
    """Lets SQLite report a full disk for the databases of one file name."""
    refusing = _refusing(
        sqlite3.connect,
        lambda opened: opened.endswith(name),
        sqlite3.SQLITE_FULL,
    )
    patch.setattr(sqlite3, "connect", refusing)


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
        arm = patch.setattr
        arm(os, "fsync", self._failing(os.fsync))
        arm(shutil, "copyfileobj", self._failing(shutil.copyfileobj))
        arm(pathlib.Path, "chmod", self._failing(pathlib.Path.chmod))
        arm(pathlib.Path, "replace", self._failing(pathlib.Path.replace))
        unlink = self._failing(pathlib.Path.unlink, removes=True)
        arm(pathlib.Path, "unlink", unlink)
        arm(os, "open", self._failing(os.open, applies=_creates))
        connect = self._failing(
            sqlite3.connect,
            applies=_opens_a_file,
            failure=self._sqlite_failure,
        )
        arm(sqlite3, "connect", connect)

    def _fails(self, *, removes: bool) -> bool:
        self._steps += 1
        if self._steps == self._step:
            self.failed = True
            return True
        return self._stays and self.failed and not removes

    def _failure(self) -> OSError:
        return OSError(self._error, os.strerror(self._error))

    def _sqlite_failure(self) -> sqlite3.OperationalError:
        error = sqlite3.OperationalError(os.strerror(self._error))
        error.sqlite_errorcode = _SQLITE_CODES[self._error]
        return error

    def _failing[**Parameters, Result](
        self,
        real: Callable[Parameters, Result],
        *,
        removes: bool = False,
        applies: Callable[[tuple[object, ...]], bool] = lambda _: True,
        failure: Callable[[], Exception] | None = None,
    ) -> Callable[Parameters, Result]:
        def failing(
            *args: Parameters.args, **kwargs: Parameters.kwargs
        ) -> Result:
            if applies(args) and self._fails(removes=removes):
                raise (failure or self._failure)()
            return real(*args, **kwargs)

        return failing
