"""Releases a generated attachment once to its original browser session."""

import asyncio

import fastapi
from starlette import types

from app import api_models
from app.authentication import downloads
from app.authentication import installation
from app.authentication import registry
from app.web import exception_handlers

TOTAL_SECONDS = 300


def _key(request: fastapi.Request) -> str:
    values = [
        field.strip().partition("=")[2]
        for header in request.headers.getlist("cookie")
        for field in header.split(";")
        if field.partition("=")[0].strip() == registry.COOKIE
    ]
    return registry.fingerprint(values[0]) if len(values) == 1 else ""


def _unavailable() -> fastapi.Response:
    return exception_handlers.refusal(
        api_models.ErrorCode.ATTACHMENT_UNAVAILABLE,
        "This download is unavailable.",
        404,
    )


class _Transfer(fastapi.Response):
    """Keeps a place occupied until the file has left the application."""

    def __init__(
        self,
        outputs: downloads.Outputs,
        output: downloads.Output,
        file: downloads.File,
    ) -> None:
        super().__init__(
            file.data,
            media_type=file.media_type,
            headers={"content-disposition": file.disposition},
        )
        self._outputs = outputs
        self._output = output

    async def __call__(
        self, scope: types.Scope, receive: types.Receive, send: types.Send
    ) -> None:
        del scope, receive

        async def bounded(message: types.Message) -> None:
            async with asyncio.timeout(downloads.SEND_SECONDS):
                await send(message)

        try:
            async with asyncio.timeout(TOTAL_SECONDS):
                await bounded(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": self.raw_headers,
                    }
                )
                for start in range(0, len(self.body), 65536):
                    # A copy: a failure's traceback would keep a view's file.
                    await bounded(
                        {
                            "type": "http.response.body",
                            "body": self.body[start : start + 65536],
                            "more_body": True,
                        }
                    )
                await bounded({"type": "http.response.body", "body": b""})
        finally:
            self.body = b""
            self._outputs.finish(self._output)


def release(request: fastapi.Request) -> fastapi.Response:
    """Returns the requested file only on the first authorized claim."""
    site = installation.active(request)
    if not site:
        return _unavailable()
    with site.registry.locked(_key(request)) as session:
        if not session:
            return exception_handlers.refusal(
                api_models.ErrorCode.LOGIN_REQUIRED,
                "Sign in and try again.",
                401,
            )
        if "range" in request.headers:
            return _unavailable()
        claimed = site.outputs.claim(request.path_params["request_id"], session)
    if claimed is None:
        return _unavailable()
    return _Transfer(site.outputs, *claimed)
