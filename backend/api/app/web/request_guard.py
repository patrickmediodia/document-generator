"""Checks a request's source and size before its body is parsed."""

from collections.abc import Callable, Coroutine
import contextlib

import fastapi
from fastapi import params
from fastapi import routing
from starlette import exceptions
from starlette import types

from app import api_models
from app import errors
from app.processing import uploads
from app.web import dependencies
from app.web import local_source

MAX_BODY_BYTES = 1024 * 1024
_TOO_SLOW = "The answers took too long to arrive. Try again."
_Handler = Callable[[fastapi.Request], Coroutine[None, None, fastapi.Response]]


def register_queue(application: fastapi.FastAPI) -> params.Depends:
    """Returns a startup hook exposing the fill queue before body parsing."""

    async def register(queue: dependencies.DocumentQueueDep) -> None:
        application.state.document_queue = queue

    return params.Depends(register, scope="lifespan")


async def _admit(request: fastapi.Request) -> fastapi.Request:
    """Reads the body of a local request, if it is small enough.

    Returns:
        A request that gives the body that was read.

    Raises:
        errors.RefusedError: The request is too large or too slow.
    """
    async with uploads.body_limit(_TOO_SLOW):
        body = await uploads.read_within(request, MAX_BODY_BYTES)
    if body is None:
        raise errors.RefusedError(
            api_models.ErrorCode.ANSWERS_TOO_LARGE,
            "The answers are over 1 MB. Shorten them, then try again.",
        )

    replayed = False

    async def replay() -> types.Message:
        """Gives the body once, then what the client sends next.

        Returns:
            The message.
        """
        nonlocal replayed
        if replayed:
            return await request.receive()
        replayed = True
        return {"type": "http.request", "body": body, "more_body": False}

    return fastapi.Request(request.scope, replay)


class GuardedRoute(routing.APIRoute):
    """A route that admits only small requests from this computer.

    A route's dependencies run after FastAPI has read and parsed the body, so
    they are too late for these checks.
    """

    def get_route_handler(self) -> _Handler:
        """Puts the checks in front of FastAPI's own handler.

        Returns:
            The handler of the route.
        """
        handle = super().get_route_handler()

        async def guarded(request: fastapi.Request) -> fastapi.Response:
            local_source.require_local_source(request)
            with contextlib.ExitStack() as place:
                place.enter_context(request.app.state.document_queue.place())
                request.state.fill_place = place
                admitted = await _admit(request)
                try:
                    return await handle(admitted)
                except exceptions.HTTPException as error:
                    # FastAPI answers 400 for a body that it cannot decode.
                    if error.status_code != 400:
                        raise
                    raise errors.RefusedError(
                        api_models.ErrorCode.INVALID_REQUEST,
                        "The request is not valid. The answers cannot be read "
                        "as JSON.",
                    ) from error

        return guarded
