"""Creates the HTTP API of the backend."""

import pathlib

import fastapi

from app import config
from app.routers import documents
from app.routers import health
from app.routers import pdfs
from app.routers import recycle_bin
from app.routers import templates
from app.web import early_answers
from app.web import exception_handlers
from app.web import response_headers


def create_app(
    frontend_directory: pathlib.Path | None = None,
) -> fastapi.FastAPI:
    """Builds an application with its own store and locks.

    Args:
        frontend_directory: The built frontend to serve beside the API, or None
            to serve only the API, with the pages that document it.

    Returns:
        The application. It reads the settings and opens the store when it
        starts.

    Raises:
        RuntimeError: The frontend folder does not exist or has no index.html.
    """
    # The API's pages run scripts from other sites, so they are never served
    # where the app's page is.
    serves_page = frontend_directory is not None
    application = fastapi.FastAPI(
        title="Backend API",
        generate_unique_id_function=lambda route: route.name,
        docs_url=None if serves_page else "/docs",
        redoc_url=None if serves_page else "/redoc",
    )
    api_pages = (
        application.docs_url,
        application.redoc_url,
        application.swagger_ui_oauth2_redirect_url,
    )
    # The policy would leave these pages blank.
    application.add_middleware(
        response_headers.ResponseHeaders,
        paths_without_policy=frozenset(
            path for path in api_pages if path and not serves_page
        ),
    )
    # Added last, so that it is outside every other answer.
    application.add_middleware(early_answers.EarlyAnswers)
    exception_handlers.register(application)
    application.include_router(health.router)
    application.include_router(templates.router)
    application.include_router(documents.router)
    application.include_router(pdfs.router)
    application.include_router(recycle_bin.router)
    if frontend_directory is not None:
        # The page has one address, so any other unknown path stays a 404.
        application.frontend(
            "/", directory=frontend_directory, fallback=None, check_dir=True
        )
        if not (frontend_directory / "index.html").is_file():
            raise RuntimeError(
                f"The frontend folder '{frontend_directory}' has no "
                "index.html. Build the frontend first."
            )
    return application


# Uvicorn loads app.main:app.
app = create_app(config.read_frontend_directory())
