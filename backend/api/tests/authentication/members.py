"""Signs people in and starts their saves, for the tests of sign-in."""

from collections.abc import Iterator, Mapping
import contextlib
import pathlib
import re

import apps
from fastapi import testclient
import pytest
from starlette import types

from app import api_models
from authentication import provider

FRAME = {
    "sec-fetch-site": "same-origin",
    "sec-fetch-mode": "navigate",
    "sec-fetch-dest": "iframe",
}
ANSWERS = {"format": "word", "answers": {"name:a": "Private"}}


def sign_in(
    site: testclient.TestClient,
    issuer: provider.Provider,
    subject: str = "subject-1",
) -> None:
    """Signs in and sends the account's headers with later requests."""
    issuer.claims["sub"] = subject
    assert issuer.login(site) == "/"
    session = api_models.Session.model_validate_json(
        site.get("/api/session").content
    )
    assert session.person
    site.headers.update(
        {
            "origin": provider.ADDRESS,
            "X-Document-Account": session.person.account_tag,
        }
    )


def limit(
    monkeypatch: pytest.MonkeyPatch, per_person: int, overall: int
) -> None:
    """Sets both transfer limits for the next start."""
    for name, value in (("_PER_PERSON", per_person), ("", overall)):
        monkeypatch.setenv("DOCGEN_SIGNED_IN_TRANSFERS" + name, str(value))


def scope(
    site: testclient.TestClient,
    method: str,
    path: str,
    headers: Mapping[str, str],
) -> types.Scope:
    """Describes this browser's request, for a test that answers it by hand.

    Returns:
        The request's ASGI scope.
    """
    sent = {
        "host": "app.example.org",
        "cookie": "__Host-session=" + site.cookies["__Host-session"],
        **headers,
    }
    return {
        "type": "http",
        "method": method,
        "scheme": "https",
        "path": path,
        "query_string": b"",
        "headers": [(k.encode(), v.encode()) for k, v in sent.items()],
        "state": dict(site.app_state),
    }


@contextlib.contextmanager
def started(
    data_directory: pathlib.Path,
) -> Iterator[testclient.TestClient]:
    """Runs the app at its public address.

    Yields:
        A browser of the app.
    """
    with testclient.TestClient(
        apps.create(data_directory),
        base_url=provider.ADDRESS,
        follow_redirects=False,
    ) as site:
        yield site


@contextlib.contextmanager
def ready(
    site: testclient.TestClient,
    url: str,
    body: Mapping[str, object] | None = None,
) -> Iterator[tuple[str, Iterator[bytes]]]:
    """Starts a save and holds its stream open.

    Yields:
        The path of the file, and the rest of the stream.
    """
    with site.stream("POST", url, json=body or ANSWERS) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/plain")
        assert response.headers["cache-control"] == "no-store"
        assert "content-encoding" not in response.headers
        assert response.headers["x-accel-buffering"] == "no"
        stream = response.iter_bytes()
        match = re.fullmatch(
            rb"ready ([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
            rb"[89ab][0-9a-f]{3}-[0-9a-f]{12})\n",
            next(stream),
        )
        assert match
        yield "/api/downloads/" + match[1].decode(), stream
