"""Decides whether a request came from the app on this computer."""

import re
import urllib.parse

import fastapi

from app import api_models
from app import errors

_LOCAL_HOST = re.compile(
    r"(localhost|127\.0\.0\.1|\[::1\])(:\d+)?", re.IGNORECASE
)


def _from_this_computer(request: fastapi.Request) -> bool:
    host = request.headers.get("host", "")
    # A foreign name that resolves to this machine is not a local host.
    if not _LOCAL_HOST.fullmatch(host):
        return False
    if request.method == "GET":
        return True
    # Sec-Fetch-Site comes first: the development proxy changes Host but not
    # Origin, so comparing those two would refuse the app's own pages.
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site == "same-origin"
    origin = request.headers.get("origin")
    if origin is None:
        # Not a current browser. The content type of an upload and the DELETE
        # method still make an older browser ask for permission first.
        return True
    return urllib.parse.urlsplit(origin).netloc.lower() == host.lower()


def require_local_source(request: fastapi.Request) -> None:
    """Rejects requests from other hosts and websites.

    Args:
        request: The request, whose body is left unread.

    Raises:
        errors.RefusedError: The request is not allowed.
    """
    if request.state.installation is None and not _from_this_computer(request):
        raise errors.RefusedError(
            api_models.ErrorCode.REQUEST_NOT_ALLOWED,
            "This request did not come from the app on this computer. Open the "
            "app at localhost and try again.",
        )
