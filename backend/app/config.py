"""Reads the application's settings from the environment."""

import dataclasses
import os
import pathlib

_DEFAULT_DATA_DIRECTORY = pathlib.Path(__file__).resolve().parents[1] / "data"


@dataclasses.dataclass(frozen=True)
class Settings:
    """What can be configured.

    Attributes:
        data_directory: Where templates are kept.
    """

    data_directory: pathlib.Path


def read_settings() -> Settings:
    """Reads the settings.

    Returns:
        DOCGEN_DATA_DIR as the data directory, or backend/data when it is unset
        or empty.
    """
    directory = os.environ.get("DOCGEN_DATA_DIR") or _DEFAULT_DATA_DIRECTORY
    return Settings(data_directory=pathlib.Path(directory))


def read_frontend_directory() -> pathlib.Path | None:
    """Reads where the built frontend is.

    Returns:
        DOCGEN_FRONTEND_DIR, or None when it is unset or empty, which leaves
        the frontend unserved.
    """
    directory = os.environ.get("DOCGEN_FRONTEND_DIR")
    return pathlib.Path(directory) if directory else None


def read_backup_directory() -> pathlib.Path | None:
    """Reads where copies of the library are saved.

    Returns:
        DOCGEN_BACKUP_DIR, or None when it is unset or empty.
    """
    directory = os.environ.get("DOCGEN_BACKUP_DIR")
    return pathlib.Path(directory) if directory else None
