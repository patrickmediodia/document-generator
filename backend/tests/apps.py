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
) -> fastapi.FastAPI:
    """Builds an application with replaced settings and, optionally, clock.

    Args:
        directory: The data directory.
        clock: Gives the upload time of a new template.

    Returns:
        The application, which has not started.
    """
    application = main.create_app()
    settings = config.Settings(data_directory=directory)
    application.dependency_overrides[dependencies.get_settings] = lambda: (
        settings
    )
    if clock is not None:
        application.dependency_overrides[dependencies.get_clock] = lambda: clock
    return application
