"""Checks who receives stored previews and thumbnails, and how many at once."""

import asyncio
from collections.abc import AsyncIterator, Callable, Iterator
from concurrent import futures
import contextlib
import gc
import pathlib
import threading
import time
from unittest import mock
import uuid

from fastapi import testclient
import httpx2
from joserfc import jwt
import prepared
import pytest
from starlette import types

from app import api_models
from app.library import gallery_reader
from app.processing import uploads
from app.web import preview
from authentication import members
from authentication import provider

_PDF = b"%PDF-1.7\n" + bytes(600_000) + b"%%EOF"
_OWN = "You have too many previews loading. Try again when one finishes."
_EVERYONE = "Too many previews are loading. Try again later."
_KINDS = ("preview", "thumbnail")
_EVENT = "http://schemas.openid.net/event/backchannel-logout"


@pytest.fixture(name="template")
def _template(data_directory: pathlib.Path) -> str:
    return f"/api/templates/{prepared.ready(data_directory, _PDF)}"


@pytest.fixture(name="member")
def _member(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    template: str,
) -> Iterator[testclient.TestClient]:
    assert template
    with members.started(data_directory) as site:
        members.sign_in(site, issuer)
        yield site


def _marker(kind: str) -> dict[str, str]:
    return {f"x-{kind}": "1"}


def _expected(kind: str) -> bytes:
    return prepared.PNG if kind == "thumbnail" else _PDF


def _get(
    site: testclient.TestClient,
    template: str,
    kind: str,
    **headers: str,
) -> httpx2.Response:
    return site.get(f"{template}/{kind}", headers=_marker(kind) | headers)


def _private(response: httpx2.Response) -> None:
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"


def _refused(response: httpx2.Response, status: int, code: str) -> str:
    _private(response)
    assert response.status_code == status, response.content
    assert "etag" not in response.headers
    error = api_models.ErrorResponse.model_validate_json(response.content)
    assert error.code.value == code
    return error.message


class _Reading:
    """A member's read that stops taking bytes after the first piece."""

    def __init__(
        self,
        site: testclient.TestClient,
        template: str,
        kind: str,
        blocked: threading.Event | None = None,
    ) -> None:
        """Starts the read as the browser that is signed in now."""
        assert site.portal
        self._portal = site.portal
        self.blocked = blocked or threading.Event()
        self.received = bytearray()
        self.status = 0
        self.tag = ""
        self._resume = asyncio.Event()
        self._gone = asyncio.Event()
        self._asked = False
        headers = _marker(kind) | {
            "x-document-account": site.headers["X-Document-Account"]
        }
        scope = members.scope(site, "GET", f"{template}/{kind}", headers)
        self.task = self._portal.start_task_soon(
            site.app, scope, self._receive, self._send
        )
        self.task.add_done_callback(lambda _: self.blocked.set())
        assert self.blocked.wait(10)

    async def _receive(self) -> types.Message:
        if not self._asked:
            self._asked = True
            return {"type": "http.request", "body": b""}
        await self._gone.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: types.Message) -> None:
        if message["type"] == "http.response.start":
            self.status = message["status"]
            self.tag = dict(message["headers"]).get(b"etag", b"").decode()
        else:
            self.received.extend(message["body"])
            self.blocked.set()
            if self.status == 200:
                await self._resume.wait()

    def finish(self) -> None:
        """Takes the rest of the file."""
        self._portal.call(self._resume.set)
        self.task.result(timeout=10)

    def depart(self) -> None:
        """Ends the connection, without waiting for the app."""
        self._portal.call(self._gone.set)

    def leave(self) -> None:
        """Ends the connection."""
        self.depart()
        self.task.result(timeout=10)


@pytest.mark.parametrize("kind", _KINDS)
def test_member_reads(
    member: testclient.TestClient,
    issuer: provider.Provider,
    template: str,
    kind: str,
) -> None:
    """A member who uploaded nothing reads, checks and takes a range."""
    members.sign_in(member, issuer, "subject-2")
    response = _get(member, template, kind)
    assert (response.status_code, response.content) == (200, _expected(kind))
    _private(response)
    check = _get(
        member,
        template,
        kind,
        **{"x-preview-check": response.headers["etag"]},
    )
    assert (check.status_code, check.content) == (204, b"")
    _private(check)
    part = _get(member, template, kind, range="bytes=0-3")
    _private(part)
    if kind == "preview":
        assert (part.status_code, part.content) == (206, b"%PDF")
    else:
        assert (part.status_code, part.content) == (200, prepared.PNG)


@pytest.mark.parametrize("kind", _KINDS)
@pytest.mark.parametrize("subject", ["subject-1", "subject-2"])
def test_tags_of_other_sessions(
    member: testclient.TestClient,
    issuer: provider.Provider,
    template: str,
    kind: str,
    subject: str,
) -> None:
    """A tag works only in the session that received it."""
    tag = _get(member, template, kind).headers["etag"]
    member.cookies.clear()
    members.sign_in(member, issuer, subject)
    _refused(
        _get(member, template, kind, **{"x-preview-check": tag}),
        409,
        "preview_unavailable",
    )
    part = _get(member, template, kind, range="bytes=0-3", **{"if-range": tag})
    assert (part.status_code, part.content) == (200, _expected(kind))
    assert part.headers["etag"] != tag


@pytest.mark.parametrize("kind", _KINDS)
@pytest.mark.parametrize(
    "case",
    [
        ("body", "sign-out"),
        ("body", "expiry"),
        ("check", "sign-out"),
        ("check", "expiry"),
    ],
    ids="-".join,
)
def test_session_ends_after_the_file_is_read(
    member: testclient.TestClient,
    issuer: provider.Provider,
    template: str,
    kind: str,
    case: tuple[str, str],
) -> None:
    """Sends no byte and no approval once the session has ended."""
    step, ending = case
    headers = {}
    if step == "check":
        tag = _get(member, template, kind).headers["etag"]
        headers["x-preview-check"] = tag
    original = gallery_reader.Reader.pin

    def read_then_end(
        reader: gallery_reader.Reader,
        identifier: uuid.UUID,
        *,
        picture: bool,
    ) -> gallery_reader.Preview:
        found = original(reader, identifier, picture=picture)
        if ending == "sign-out":
            assert member.post("/api/session/logout").status_code == 204
        else:
            clock.side_effect = lambda: issuer.now + 43200
        return found

    member.headers["cookie"] = (
        "__Host-session=" + member.cookies["__Host-session"]
    )
    with (
        mock.patch.object(time, "time", wraps=time.time) as clock,
        mock.patch.object(gallery_reader.Reader, "pin", read_then_end),
    ):
        response = _get(member, template, kind, **headers)
    _refused(response, 401, "login_required")


def _sign_out(site: testclient.TestClient, issuer: provider.Provider) -> None:
    del issuer
    assert site.post("/api/session/logout").status_code == 204


def _back_channel(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    claims = {
        "iss": provider.ISSUER,
        "aud": "app",
        "iat": issuer.now,
        "jti": "end-1",
        "sid": "first",
        "events": {_EVENT: {}},
    }
    token = jwt.encode({"alg": "RS256"}, claims, provider.KEY)
    response = site.post(
        "/api/session/backchannel-logout", data={"logout_token": token}
    )
    assert response.status_code == 200


def _wait(site: testclient.TestClient, issuer: provider.Provider) -> None:
    del site, issuer


@pytest.fixture(name="one_place")
def _one_place(monkeypatch: pytest.MonkeyPatch) -> None:
    members.limit(monkeypatch, 1, 1)


def _sign_in_near_expiry(
    site: testclient.TestClient, issuer: provider.Provider, seconds_left: int
) -> None:
    auth_time = int(time.time()) - 43200 + seconds_left
    issuer.claims["auth_time"] = min(issuer.now, auth_time)
    members.sign_in(site, issuer)


@pytest.mark.usefixtures("one_place")
@pytest.mark.parametrize("kind", _KINDS)
@pytest.mark.parametrize(
    "case",
    [(_sign_out, 43200), (_back_channel, 43200), (_wait, 5)],
    ids=["sign-out", "back-channel logout", "expiry"],
)
def test_session_ends_during_a_stalled_send(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    template: str,
    kind: str,
    case: tuple[
        Callable[[testclient.TestClient, provider.Provider], None], int
    ],
) -> None:
    """Stops a reader who takes nothing, and frees the only place."""
    end, seconds_left = case
    with members.started(data_directory) as site:
        _sign_in_near_expiry(site, issuer, seconds_left)
        reading = _Reading(site, template, kind)
        assert reading.status == 200
        sent = len(reading.received)
        end(site, issuer)
        reading.task.result(timeout=10)
        assert len(reading.received) == sent
        del issuer.claims["auth_time"]
        members.sign_in(site, issuer)
        assert _get(site, template, kind).status_code == 200


@pytest.mark.parametrize("kind", _KINDS)
def test_expiry_before_the_file_is_read(
    member: testclient.TestClient,
    issuer: provider.Provider,
    template: str,
    kind: str,
) -> None:
    """Looks nothing up for a session that ended after the request began."""
    original = uploads.body_limit

    @contextlib.asynccontextmanager
    async def read_body_then_expire(message: str) -> AsyncIterator[None]:
        async with original(message):
            yield
        clock.side_effect = lambda: issuer.now + 43200

    with (
        mock.patch.object(time, "time", wraps=time.time) as clock,
        mock.patch.object(uploads, "body_limit", read_body_then_expire),
        mock.patch.object(gallery_reader.Reader, "pin") as lookup,
    ):
        response = _get(member, template, kind)
    _refused(response, 401, "login_required")
    lookup.assert_not_called()


def test_expiry_between_pieces(
    member: testclient.TestClient,
    issuer: provider.Provider,
    monkeypatch: pytest.MonkeyPatch,
    template: str,
) -> None:
    """Checks the session before every piece, not only when it is ended."""
    reading = _Reading(member, template, "preview")
    sent = len(reading.received)
    assert 0 < sent < len(_PDF)
    monkeypatch.setattr(time, "time", lambda: issuer.now + 43200)
    reading.finish()
    assert len(reading.received) == sent


@pytest.mark.parametrize("kind", _KINDS)
@pytest.mark.parametrize(
    "headers",
    [
        [("origin", "https://other.example.org")],
        [("sec-fetch-site", "cross-site")],
        [("host", "localhost")],
    ],
)
def test_foreign_source_with_an_encoded_line_break(
    member: testclient.TestClient,
    template: str,
    kind: str,
    headers: list[tuple[str, str]],
) -> None:
    """An odd path gets nothing, and so skips no rule."""
    with mock.patch.object(gallery_reader.Reader, "pin") as lookup:
        for end in ("%0A", "%0D", "%00", "%7F"):
            response = member.get(
                f"{template}/{kind}{end}",
                headers=[*_marker(kind).items(), *headers],
            )
            assert response.status_code == 404
            assert "etag" not in response.headers
        lookup.assert_not_called()


def _tag_of(reading: _Reading) -> str:
    assert reading.status == 200
    return reading.tag


def _busy(
    site: testclient.TestClient, template: str, tag: str, message: str
) -> None:
    for response in (
        _get(site, template, "preview"),
        _get(site, template, "thumbnail"),
        _get(site, template, "preview", range="bytes=1-"),
        _get(site, template, "preview", **{"x-preview-check": tag}),
    ):
        assert _refused(response, 503, "server_busy") == message


def test_limits_of_each_person_and_everyone(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    template: str,
) -> None:
    """Counts reads and checks by person, apart from saves."""
    members.limit(monkeypatch, 2, 3)
    save = template + "/documents"
    with members.started(data_directory) as site:
        members.sign_in(site, issuer)
        first = _Reading(site, template, "preview")
        site.cookies.clear()
        members.sign_in(site, issuer)
        second = _Reading(site, template, "preview")
        tag = _tag_of(second)
        _busy(site, template, tag, _OWN)
        with members.ready(site, save):
            pass
        site.cookies.clear()
        members.sign_in(site, issuer, "subject-2")
        assert _get(site, template, "preview").status_code == 200
        third = _Reading(site, template, "preview")
        site.cookies.clear()
        members.sign_in(site, issuer, "subject-3")
        _busy(site, template, tag, _EVERYONE)
        with members.ready(site, save):
            pass
        for reading in (first, second, third):
            reading.finish()


@pytest.mark.parametrize(
    "free", [_Reading.finish, _Reading.leave], ids=["finish", "leave"]
)
@pytest.mark.parametrize("kind", _KINDS)
def test_frees_a_place(
    member: testclient.TestClient,
    template: str,
    kind: str,
    free: Callable[[_Reading], None],
) -> None:
    """A finished and an abandoned read give their place back."""
    readings = [_Reading(member, template, kind) for _ in range(5)]
    _refused(_get(member, template, kind), 503, "server_busy")
    free(readings.pop())
    assert _get(member, template, kind).status_code == 200
    for reading in readings:
        reading.leave()


@contextlib.contextmanager
def _stalled(
    step: str, *, fails: bool
) -> Iterator[tuple[threading.Event, threading.Event]]:
    """Holds up the first call of one step of a read, in its thread.

    Yields:
        What the call sets on entry, and what it then waits for.
    """
    entered, resume = threading.Event(), threading.Event()
    original = getattr(gallery_reader.Reader, step)

    def stall(*args: object, **options: object) -> object:
        if not entered.is_set():
            entered.set()
            assert resume.wait(10)
            if fails:
                raise OSError("made-up failure")
        return original(*args, **options)

    with mock.patch.object(gallery_reader.Reader, step, stall):
        try:
            yield entered, resume
        finally:
            resume.set()


@contextlib.contextmanager
def _without_cycle_collector() -> Iterator[None]:
    gc.collect()
    gc.disable()
    try:
        yield
    finally:
        gc.enable()


def _files_held() -> int:
    # anyio's worker thread drops what it worked on only after it reports.
    deadline = time.monotonic() + 5
    while (
        held := sum(
            isinstance(kept, gallery_reader.Preview)
            for kept in gc.get_objects()
        )
    ) and time.monotonic() < deadline:
        time.sleep(0.01)
    return held


def _expect_one_free_place(
    site: testclient.TestClient, template: str, kind: str
) -> None:
    last = _Reading(site, template, kind)
    assert last.status == 200
    _refused(_get(site, template, kind), 503, "server_busy")
    last.leave()


@pytest.mark.usefixtures("one_place")
@pytest.mark.parametrize(
    "ending", ["leave", "sign-out", "failed read", "leave, then time limit"]
)
@pytest.mark.parametrize(
    "case",
    [(kind, step) for kind in _KINDS for step in ("pin", "require_current")],
    ids="-".join,
)
def test_abandoned_read_keeps_its_place(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    template: str,
    case: tuple[str, str],
    ending: str,
) -> None:
    """The place is taken until the thread that reads has finished."""
    kind, step = case
    limit = 0.2 if ending == "leave, then time limit" else 60
    with members.started(data_directory) as site:
        members.sign_in(site, issuer)
        with (
            _stalled(step, fails=ending == "failed read") as (entered, resume),
            mock.patch.object(preview, "_SEND_SECONDS", limit),
        ):
            reading = _Reading(site, template, kind, entered)
            if ending == "sign-out":
                _sign_out(site, issuer)
                members.sign_in(site, issuer)
            else:
                reading.depart()
            assert not futures.wait([reading.task], timeout=0.5).done
            _refused(_get(site, template, kind), 503, "server_busy")
            resume.set()
            assert futures.wait([reading.task], timeout=10).done
        _expect_one_free_place(site, template, kind)


@pytest.mark.parametrize("step", ["pin", "require_current", "send"])
@pytest.mark.parametrize("kind", _KINDS)
def test_abandoned_read_lets_go_of_the_file(
    member: testclient.TestClient, template: str, kind: str, step: str
) -> None:
    """Freed at once: the cycle collector does not go by how much it holds."""
    with _without_cycle_collector():
        if step == "send":
            _Reading(member, template, kind).leave()
        else:
            with _stalled(step, fails=False) as (entered, resume):
                reading = _Reading(member, template, kind, entered)
                reading.depart()
                assert not futures.wait([reading.task], timeout=0.5).done
                resume.set()
                reading.task.result(timeout=10)
            del reading
        assert _files_held() == 0


@pytest.mark.parametrize("kind", _KINDS)
def test_timeout_frees_a_place(
    member: testclient.TestClient,
    monkeypatch: pytest.MonkeyPatch,
    template: str,
    kind: str,
) -> None:
    """A read that runs out of time gives its place back."""
    kept = [_Reading(member, template, kind) for _ in range(4)]
    monkeypatch.setattr(preview, "_SEND_SECONDS", 0.2)
    slow = _Reading(member, template, kind)
    assert isinstance(slow.task.exception(timeout=10), TimeoutError)
    assert _get(member, template, kind).status_code == 200
    for reading in kept:
        reading.leave()


def test_checks_give_their_place_back(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    template: str,
) -> None:
    """Accepted and refused checks leave the only place free."""
    members.limit(monkeypatch, 1, 1)
    with members.started(data_directory) as site:
        members.sign_in(site, issuer)
        tag = _get(site, template, "preview").headers["etag"]
        for value, status in ((tag, 204), ('"old"', 409), (tag, 204)):
            response = _get(
                site, template, "preview", **{"x-preview-check": value}
            )
            assert response.status_code == status


def test_preview_with_every_download_place_taken(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    template: str,
) -> None:
    """Saves that fill their pool hold up no stored read."""
    members.limit(monkeypatch, 1, 1)
    with members.started(data_directory) as site:
        members.sign_in(site, issuer)
        save = template + "/documents"
        with members.ready(site, save):
            response = site.post(save, json=members.ANSWERS)
            assert _refused_save(response) == "server_busy"
            assert _get(site, template, "preview").status_code == 200


def _refused_save(response: httpx2.Response) -> str:
    return api_models.ErrorResponse.model_validate_json(
        response.content
    ).code.value


def test_limits_above_twenty(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    template: str,
) -> None:
    """Refuses stored reads at exactly the configured numbers."""
    members.limit(monkeypatch, 25, 30)
    with members.started(data_directory) as site:
        members.sign_in(site, issuer)
        held = [_Reading(site, template, "preview") for _ in range(25)]
        tag = _tag_of(held[0])
        _busy(site, template, tag, _OWN)
        site.cookies.clear()
        members.sign_in(site, issuer, "subject-2")
        held += [_Reading(site, template, "thumbnail") for _ in range(5)]
        _busy(site, template, tag, _EVERYONE)
        assert {reading.status for reading in held} == {200}
        for reading in held:
            reading.leave()
        assert _get(site, template, "preview").status_code == 200
