"""Decides who may receive a stored preview or thumbnail, at every release."""

import asyncio
import contextlib

import fastapi

from app import api_models
from app import errors
from app.authentication import installation
from app.authentication import registry
from app.web import local_source


class Access:
    """The access that one request for a stored file began with.

    Only the application's event loop may use it: finding a session expired
    ends it.
    """

    def __init__(self, request: fastapi.Request) -> None:
        """Keeps the session that the request began with, if sign-in is on."""
        self._request = request
        self._site = installation.active(request)
        self._session: registry.Session | None = (
            request.state.session if self._site else None
        )

    @property
    def local(self) -> bool:
        """Whether this is the local app, which has no sign-in."""
        return self._site is None

    def context(self) -> str:
        """Returns what a file's tag is bound to, besides the file."""
        origin = local_source.preview_origin(self._request)
        if self.local:
            return origin
        return f"{origin}\0{installation.key(self._request)}"

    def require(self) -> None:
        """Checks that a release is still allowed.

        Raises:
            errors.RefusedError: The request is not from the local app, or the
                session that it began with has ended.
        """
        if self._site is None:
            if not local_source.permits_preview(self._request):
                raise errors.RefusedError(
                    api_models.ErrorCode.REQUEST_NOT_ALLOWED,
                    "Open the preview on the local app with sign-in off.",
                )
        elif (
            self._site.registry.get(installation.key(self._request))
            is not self._session
        ):
            raise errors.RefusedError(
                api_models.ErrorCode.LOGIN_REQUIRED, "Sign in and try again."
            )

    def place(self) -> contextlib.AbstractContextManager[None]:
        """Returns a member's place for one release.

        The local app's sends are limited elsewhere, and its display checks
        take no place.

        Returns:
            What holds the place for a block.
        """
        if self._site is None or self._session is None:
            return contextlib.nullcontext()
        return self._site.previews.hold(self._session.person.account_tag)

    async def ended(self) -> None:
        """Returns once the session ends, and never for the local app."""
        if self._session is None:
            await asyncio.get_running_loop().create_future()
        else:
            await self._session.ended.wait()
