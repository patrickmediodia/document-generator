"""Holds capacity through delivery of a blank PDF to its original session."""

import asyncio
from collections.abc import AsyncIterator
import uuid

import fastapi
from starlette import types

from app import api_models
from app.authentication import downloads
from app.authentication import installation
from app.web import exception_handlers


async def reserve(
    template_id: uuid.UUID,
    body: api_models.PreviewRequest,
    request: fastapi.Request,
) -> AsyncIterator[uuid.UUID]:
    """Reserves capacity after validation, until the response ends.

    Yields:
        The template to render.
    """
    del body
    if site := installation.active(request):
        with site.outputs.reserve(request.state.session):
            yield template_id
    else:
        yield template_id


class Preview(fastapi.Response):
    """Sends the PDF only while its original session can authorize release."""

    media_type = "application/pdf"

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        """Checks the session after conversion and bounds the send time."""
        request = fastapi.Request(scope)
        site = installation.active(request)
        if (
            site
            and site.registry.get(installation.key(request))
            is not request.state.session
        ):
            denied = exception_handlers.refusal(
                api_models.ErrorCode.LOGIN_REQUIRED,
                "Sign in and try again.",
                401,
            )
            await denied(scope, receive, send)
            return
        async with asyncio.timeout(downloads.SEND_SECONDS):
            await super().__call__(scope, receive, send)
