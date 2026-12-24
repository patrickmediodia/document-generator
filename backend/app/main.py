"""Creates the Documents Generator HTTP API."""

import fastapi

from app import exception_handlers
from app.routers import health
from app.routers import templates


def create_app() -> fastapi.FastAPI:
    """Builds an application with its own store and locks.

    Returns:
        The application. It reads the settings and opens the store when it
        starts.
    """
    application = fastapi.FastAPI(title="Documents Generator API")
    exception_handlers.register(application)
    application.include_router(health.router)
    application.include_router(templates.router)
    return application


# Uvicorn loads app.main:app.
app = create_app()
