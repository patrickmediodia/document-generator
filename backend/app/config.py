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
