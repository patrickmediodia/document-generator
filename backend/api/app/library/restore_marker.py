"""Remembers on the disk that a restore has begun and not finished.

Until then the `files` folder may hold files that no record names. The next
start removes them, which it never does without the marker.
"""

from app.library import file_folder

_NAME = "restore.unfinished"


def write(library: file_folder.FileFolder) -> None:
    """Puts the marker on the disk, before the first file is put back.

    Raises:
        OSError: It cannot be written.
        StorageError: It may not stay through a power cut.
    """
    (library.directory / _NAME).touch(mode=0o600)
    library.flush()


def is_there(library: file_folder.FileFolder) -> bool:
    """Looks for the marker.

    Returns:
        True if a restore has not finished.
    """
    return (library.directory / _NAME).exists()


def remove(library: file_folder.FileFolder) -> None:
    """Removes the marker, once no file is left without a record.

    Raises:
        OSError: It cannot be removed.
    """
    (library.directory / _NAME).unlink(missing_ok=True)
