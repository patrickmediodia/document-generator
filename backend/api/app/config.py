"""Reads the application's settings from the environment."""

import contextlib
import os
import pathlib
from typing import Annotated

import pydantic
import pydantic_settings

from app import errors

_DEFAULT_DATA_DIRECTORY = pathlib.Path(__file__).resolve().parents[2] / "data"
_DEFAULT_LIMIT_GB = "50"
_GIGABYTE = 1024**3


class _Environment(pydantic_settings.BaseSettings):
    """Values that environment variables of exactly these names set."""

    # An empty variable means the default, like one that is unset. Code may
    # build by field name, but a variable of that name would then be read too.
    # The prefix applies to field names only, and no variable's name holds "=".
    model_config = pydantic_settings.SettingsConfigDict(
        case_sensitive=True,
        env_ignore_empty=True,
        env_prefix="=",
        frozen=True,
        validate_by_name=True,
    )


def _parted_as_path(value: object) -> object:
    if isinstance(value, str):
        return tuple(filter(None, value.split(os.pathsep)))
    return value


class Settings(_Environment):
    """What can be configured.

    Attributes:
        data_directory: Where templates are kept.
        converter_folders: The folders that converters connect in, one each.
        frontend_directory: The built frontend, or None to leave it unserved.
        backup_directory: Where copies of the library are saved, or None when
            no folder is named.
    """

    data_directory: pathlib.Path = pydantic.Field(
        _DEFAULT_DATA_DIRECTORY, validation_alias="DOCGEN_DATA_DIR"
    )
    # `NoDecode` keeps the variable from being read as JSON.
    converter_folders: Annotated[
        tuple[pathlib.Path, ...],
        pydantic_settings.NoDecode,
        pydantic.BeforeValidator(_parted_as_path),
    ] = pydantic.Field((), validation_alias="DOCGEN_CONVERTER_FOLDERS")
    frontend_directory: pathlib.Path | None = pydantic.Field(
        None, validation_alias="DOCGEN_FRONTEND_DIR"
    )
    backup_directory: pathlib.Path | None = pydantic.Field(
        None, validation_alias="DOCGEN_BACKUP_DIR"
    )


class _LibraryLimit(_Environment):
    """The limit, apart from `Settings` so that only its reader refuses it."""

    gigabytes: str = pydantic.Field(
        _DEFAULT_LIMIT_GB, validation_alias="DOCGEN_LIBRARY_LIMIT_GB"
    )


def read_settings() -> Settings:
    """Reads the settings.

    Returns:
        DOCGEN_DATA_DIR as the data directory, or backend/data when it is unset
        or empty. The converter folders are those that
        DOCGEN_CONVERTER_FOLDERS lists, parted as in PATH. DOCGEN_FRONTEND_DIR
        and DOCGEN_BACKUP_DIR are None when unset or empty.
    """
    return Settings()


def read_frontend_directory() -> pathlib.Path | None:
    """Reads where the built frontend is.

    Returns:
        DOCGEN_FRONTEND_DIR, or None when it is unset or empty, which leaves
        the frontend unserved.
    """
    return read_settings().frontend_directory


def read_library_limit() -> int:
    """Reads how much the library may hold.

    Returns:
        DOCGEN_LIBRARY_LIMIT_GB in bytes, or 50 GB when it is unset or empty.

    Raises:
        StartError: It is not a whole number above 0.
    """
    value = _LibraryLimit().gigabytes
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
    return read_settings().backup_directory
