"""Builds applications that store templates where a test says."""

from collections.abc import Callable
import datetime
import pathlib

import fastapi

from app import config
from app import dependencies
from app import main


def create(
    directory: pathlib.Path,
    clock: Callable[[], datetime.datetime] | None = None,
    converter_folders: tuple[pathlib.Path, ...] = (),
) -> fastapi.FastAPI:
    """Builds an application with replaced settings and, optionally, clock.

    Args:
        directory: The data directory.
        clock: Gives the upload time of a new template.
        converter_folders: The folders that converters connect in.

    Returns:
        The application, which has not started.
    """
    application = main.create_app()
    settings = config.Settings(
        data_directory=directory, converter_folders=converter_folders
    )
    application.dependency_overrides[dependencies.get_settings] = lambda: (
        settings
    )
    if clock is not None:
        application.dependency_overrides[dependencies.get_clock] = lambda: clock
    return application
