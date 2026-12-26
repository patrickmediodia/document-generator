"""Reads the application's settings from the environment."""

import contextlib
import dataclasses
import os
import pathlib

from app import errors

_DEFAULT_DATA_DIRECTORY = pathlib.Path(__file__).resolve().parents[2] / "data"
_DEFAULT_LIMIT_GB = "50"
_GIGABYTE = 1024**3


@dataclasses.dataclass(frozen=True)
class Settings:
    """What can be configured.

    Attributes:
        data_directory: Where templates are kept.
        converter_folders: The folders that converters connect in, one each.
    """

    data_directory: pathlib.Path
    converter_folders: tuple[pathlib.Path, ...] = ()


def read_settings() -> Settings:
    """Reads the settings.

    Returns:
        DOCGEN_DATA_DIR as the data directory, or backend/data when it is unset
        or empty. The converter folders are those that
        DOCGEN_CONVERTER_FOLDERS lists, parted as in PATH.
    """
    directory = os.environ.get("DOCGEN_DATA_DIR") or _DEFAULT_DATA_DIRECTORY
    folders = os.environ.get("DOCGEN_CONVERTER_FOLDERS", "").split(os.pathsep)
    return Settings(
        data_directory=pathlib.Path(directory),
        converter_folders=tuple(map(pathlib.Path, filter(None, folders))),
    )


def read_frontend_directory() -> pathlib.Path | None:
    """Reads where the built frontend is.

    Returns:
        DOCGEN_FRONTEND_DIR, or None when it is unset or empty, which leaves
        the frontend unserved.
    """
    directory = os.environ.get("DOCGEN_FRONTEND_DIR")
    return pathlib.Path(directory) if directory else None


def read_library_limit() -> int:
    """Reads how much the library may hold.

    Returns:
        DOCGEN_LIBRARY_LIMIT_GB in bytes, or 50 GB when it is unset or empty.

    Raises:
        StartError: It is not a whole number above 0.
    """
    value = os.environ.get("DOCGEN_LIBRARY_LIMIT_GB") or _DEFAULT_LIMIT_GB
    # `int` alone would also take signs, spaces, underscores and other digits.
    gigabytes = 0
    if value.isascii() and value.isdigit():
        # It refuses a number with thousands of digits.
        with contextlib.suppress(ValueError):
            gigabytes = int(value)
    if not gigabytes:
        raise errors.StartError(
            "DOCGEN_LIBRARY_LIMIT_GB must be a whole number above 0, in"
            f" gigabytes, not {value!r:.40}. Nothing was changed. Correct it,"
            f" or leave it unset for {_DEFAULT_LIMIT_GB}."
        )
    return gigabytes * _GIGABYTE


def read_backup_directory() -> pathlib.Path | None:
    """Reads where copies of the library are saved.

    Returns:
        DOCGEN_BACKUP_DIR, or None when it is unset or empty.
    """
    directory = os.environ.get("DOCGEN_BACKUP_DIR")
    return pathlib.Path(directory) if directory else None
