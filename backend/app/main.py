"""Creates the Documents Generator HTTP API."""

import pathlib

import fastapi

from app import config
from app import exception_handlers
from app.routers import documents
from app.routers import health
from app.routers import templates


def create_app(
    frontend_directory: pathlib.Path | None = None,
) -> fastapi.FastAPI:
    """Builds an application with its own store and locks.

    Args:
        frontend_directory: The built frontend to serve beside the API, or None
            to serve only the API.

    Returns:
        The application. It reads the settings and opens the store when it
        starts.
    """
    application = fastapi.FastAPI(title="Documents Generator API")
    exception_handlers.register(application)
    application.include_router(health.router)
    application.include_router(templates.router)
    application.include_router(documents.router)
    if frontend_directory is not None:
        # The page has one address, so any other unknown path stays a 404.
        application.frontend(
            "/", directory=frontend_directory, fallback=None, check_dir=True
        )
    return application


# Uvicorn loads app.main:app.
app = create_app(config.read_frontend_directory())
