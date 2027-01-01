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
_DEFAULT_APP_MEMORY_GIB = 10
_DEFAULT_ACTIVE_FILLS = 10
_DEFAULT_WAITING_FILLS = 50
_DEFAULT_FILL_WAIT_SECONDS = 10
_DEFAULT_BLANK_PDF_TRANSFERS = 4
_DEFAULT_SIGNED_IN_TRANSFERS = 20
_DEFAULT_SIGNED_IN_TRANSFERS_PER_PERSON = 5
_GIGABYTE = 1024**3


def _parted_as_path(value: object) -> object:
    if isinstance(value, str):
        return tuple(filter(None, value.split(os.pathsep)))
    return value


def _whole_number(value: object) -> object:
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return value


_WholeNumber = Annotated[
    pydantic.StrictInt, pydantic.BeforeValidator(_whole_number)
]


class Settings(pydantic_settings.BaseSettings):
    """What can be configured.

    Attributes:
        data_directory: Where templates are kept.
        converter_folders: The folders that converters connect in, one each.
        frontend_directory: The built frontend, or None to leave it unserved.
        backup_directory: Where copies of the library are saved, or None when
            no folder is named.
        app_memory_gib: The memory ceiling enforced by Compose.
        active_fills: How many documents can be filled together.
        waiting_fills: Extra places for requests reading answers or waiting.
        fill_wait_seconds: Longest wait for a turn to fill.
        blank_pdf_transfers: Concurrent responses sending stored blank PDFs.
        signed_in_transfers: With sign-in on, the most downloads in progress
            for the installation.
        signed_in_transfers_per_person: The same for one account.
        library_limit_gigabytes: How much the library may hold, as written.
    """

    # `validate_by_name`, for code, also has variables read under field names.
    # The prefix hides those: no variable's name holds "=".
    model_config = pydantic_settings.SettingsConfigDict(
        case_sensitive=True,
        env_ignore_empty=True,
        env_prefix="=",
        frozen=True,
        validate_by_name=True,
    )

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
    app_memory_gib: _WholeNumber = pydantic.Field(
        _DEFAULT_APP_MEMORY_GIB,
        ge=5,
        le=10,
        validation_alias="DOCGEN_APP_MEMORY_GIB",
    )
    active_fills: _WholeNumber = pydantic.Field(
        _DEFAULT_ACTIVE_FILLS,
        ge=1,
        le=10,
        validation_alias="DOCGEN_ACTIVE_FILLS",
    )
    waiting_fills: _WholeNumber = pydantic.Field(
        _DEFAULT_WAITING_FILLS,
        ge=0,
        le=50,
        validation_alias="DOCGEN_WAITING_FILLS",
    )
    fill_wait_seconds: _WholeNumber = pydantic.Field(
        _DEFAULT_FILL_WAIT_SECONDS,
        ge=1,
        le=10,
        validation_alias="DOCGEN_FILL_WAIT_SECONDS",
    )
    blank_pdf_transfers: _WholeNumber = pydantic.Field(
        _DEFAULT_BLANK_PDF_TRANSFERS,
        ge=1,
        le=4,
        validation_alias="DOCGEN_BLANK_PDF_TRANSFERS",
    )
    signed_in_transfers: _WholeNumber = pydantic.Field(
        _DEFAULT_SIGNED_IN_TRANSFERS,
        ge=1,
        validation_alias="DOCGEN_SIGNED_IN_TRANSFERS",
    )
    signed_in_transfers_per_person: _WholeNumber = pydantic.Field(
        _DEFAULT_SIGNED_IN_TRANSFERS_PER_PERSON,
        ge=1,
        validation_alias="DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON",
    )
    # Text, so that a wrong limit does not stop what reads other settings.
    library_limit_gigabytes: str = pydantic.Field(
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


def read_transfer_limits() -> tuple[int, int]:
    """Reads how many downloads a signed-in installation has in progress.

    Returns:
        The limit for one account, then the limit for the installation.

    Raises:
        StartError: One account's limit is above the installation's.
    """
    settings = read_settings()
    per_person = settings.signed_in_transfers_per_person
    overall = settings.signed_in_transfers
    if per_person > overall:
        raise errors.StartError(
            "DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON is"
            f" {per_person}, above DOCGEN_SIGNED_IN_TRANSFERS, which is"
            f" {overall}. Nothing was changed. Lower the first or raise the"
            " second."
        )
    return per_person, overall


def read_library_limit() -> int:
    """Reads how much the library may hold.

    Returns:
        DOCGEN_LIBRARY_LIMIT_GB in bytes, or 50 GB when it is unset or empty.

    Raises:
        StartError: It is not a whole number above 0.
    """
    value = read_settings().library_limit_gigabytes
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
