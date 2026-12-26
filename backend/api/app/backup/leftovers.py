"""Removes what an interrupted save or restore left on the library's disk."""

from collections.abc import Iterator
import contextlib
import pathlib

from app import errors
from app.library import folder_lock
from app.library import restore_marker

# The database of a save, before it moves to the backup folder.
SAVE_COPY = "save.tmp"
# The database of a restore, before it takes the library's place.
RESTORE_COPY = "templates.sqlite3.part"
# A database, and the files that SQLite makes beside it.
_ENDINGS = ("", "-journal", "-wal", "-shm")


@contextlib.contextmanager
def one_save(data_directory: pathlib.Path) -> Iterator[None]:
    """Keeps a second save of this library from starting.

    Yields:
        Nothing.

    Raises:
        LockedError: A save is running.
    """
    with folder_lock.held(
        data_directory / "files",
        exclusive=True,
        refusal="Another save is running. Wait until it has ended.",
    ):
        yield


def _remove_database(path: pathlib.Path) -> None:
    for ending in _ENDINGS:
        path.with_name(f"{path.name}{ending}").unlink(missing_ok=True)


def remove(data_directory: pathlib.Path) -> None:
    """Removes the leftovers, when the app starts.

    The caller shares the library, so no restore is running. A save may be.

    Raises:
        StartError: The library's folders cannot be opened or changed.
    """
    try:
        _remove_database(data_directory / RESTORE_COPY)
        marker = data_directory / f"{restore_marker.NAME}.part"
        marker.unlink(missing_ok=True)
        # A new library has no folder to lock yet.
        with (
            contextlib.suppress(errors.LockedError, FileNotFoundError),
            one_save(data_directory),
        ):
            _remove_database(data_directory / SAVE_COPY)
    except NotADirectoryError as error:
        raise errors.StartError(
            f'Cannot open the library in {data_directory}: "files" in it is not'
            " a folder. Nothing was changed. Move it away, and put the"
            " library's folder there or restore a saved copy."
        ) from error
    except OSError as error:
        message = errors.unopened_message(data_directory, error)
        raise errors.StartError(message) from error
