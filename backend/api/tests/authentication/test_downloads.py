"""Checks who may claim a signed-in save, and how many can be in progress."""

import asyncio
import concurrent.futures
import contextlib
import dataclasses
import gc
import json
import logging
import pathlib
import queue
import sys
import threading
import time

import apps
import converter_stand_in
from fastapi import concurrency
from fastapi import testclient
import filled
import httpx2
import pytest
from starlette import types
import stores

from app import api_models
from app import main
from app.authentication import downloads
from app.authentication import registry
from app.web import attachment
from authentication import members
from authentication import provider

_PDF = {**members.ANSWERS, "format": "pdf"}


def _refused(response: httpx2.Response, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"] == "application/json"
    assert "content-disposition" not in response.headers
    error = api_models.ErrorResponse.model_validate_json(response.content)
    assert error.code.value == code
    if status == 404:
        assert error.message == "This download is unavailable."


def test_disabled(client: testclient.TestClient) -> None:
    """Has no attachments without sign-in."""
    _refused(client.get("/api/downloads/bad"), 404, "attachment_unavailable")


@pytest.mark.usefixtures("issuer")
@pytest.mark.parametrize(
    ("path", "page"),
    [
        ("/", True),
        ("/index.html", True),
        ("/recycle-bin", True),
        ("/assets/app.js", False),
    ],
)
def test_frame(build_directory: pathlib.Path, path: str, *, page: bool) -> None:
    """Allows only the configured path on pages, preserving API protections."""
    with testclient.TestClient(
        main.create_app(build_directory), base_url=provider.ADDRESS
    ) as client:
        header = "content-security-policy"
        policy = client.get("/api/session").headers[header]
        assert "frame-src" not in policy
        assert "frame-ancestors 'none'" in policy
        if page:
            policy += f"; frame-src {provider.ADDRESS}/api/downloads/"
        client.headers["accept"] = "text/html"
        first = client.get(path)
        assert first.status_code == 200
        assert first.headers[header] == policy
        cached = client.get(
            path, headers={"if-none-match": first.headers["etag"]}
        )
        assert cached.status_code == 304
        assert cached.headers[header] == policy


@pytest.fixture(name="template")
def _template(site: testclient.TestClient, issuer: provider.Provider) -> str:
    return _upload(site, issuer)


@pytest.fixture(name="two_places")
def _two_places(monkeypatch: pytest.MonkeyPatch) -> None:
    members.limit(monkeypatch, 2, 2)


def _upload(
    site: testclient.TestClient,
    issuer: provider.Provider,
    filename: str = "Réport?.docx",
) -> str:
    members.sign_in(site, issuer)
    template = api_models.Template.model_validate_json(
        stores.upload(site, filename=filename).content
    )
    return f"/api/templates/{template.id}"


def test_word(site: testclient.TestClient, template: str) -> None:
    """Releases one file with a safe UTF-8 name to the original browser."""
    with members.ready(site, template + "/documents") as (path, stream):
        site.headers.clear()
        file = site.get(path, headers=members.FRAME)
        assert file.status_code == 200
        assert file.headers["content-type"] == stores.DOCX
        assert file.headers["cache-control"] == "no-store"
        assert file.headers["x-content-type-options"] == "nosniff"
        assert file.headers["content-length"] == str(len(file.content))
        assert (
            file.headers["content-disposition"]
            == "attachment; filename*=UTF-8''R%C3%A9port_.docx"
        )
        assert filled.shown(filled.part(file.content)) == "Private"
        assert list(stream) == [b"released\n"]
        _refused(
            site.get(path, headers=members.FRAME), 404, "attachment_unavailable"
        )


def _store_unchecked_name(data_directory: pathlib.Path, name: str) -> None:
    stores.query(data_directory, "UPDATE templates SET name = ?", name)


@pytest.mark.parametrize(
    "case",
    [
        ("Offer (v2)", "Offer%20%28v2%29"),
        (
            'A "quoted"; filename=x',
            "A%20_quoted_%3B%20filename%3Dx",
        ),
        ("Résumé 履歴", "R%C3%A9sum%C3%A9%20%E5%B1%A5%E6%AD%B4"),
        ("-a 100% 'b' #?*", "-a%20100%25%20%27b%27%20%23__"),
        ("Offer v1.", "Offer%20v1."),
        ("a\r\nSet-Cookie: b\x00\x7f", "a__Set-Cookie_%20b__"),
        ("a/b\\c", "a_b_c"),
        ("invoice\u202egpj.exe", "invoice_gpj.exe"),
        ("é" * 100, "%C3%A9" * 90),
    ],
    ids=ascii,
)
def test_saved_name(
    site: testclient.TestClient,
    template: str,
    data_directory: pathlib.Path,
    case: tuple[str, str],
) -> None:
    """Names the file after the template, safely for a header and a path."""
    name, saved = case
    _store_unchecked_name(data_directory, name)
    with members.ready(site, template + "/documents") as (path, stream):
        site.headers.clear()
        file = site.get(path, headers=members.FRAME)
        assert (
            file.headers["content-disposition"]
            == f"attachment; filename*=UTF-8''{saved}.docx"
        )
        assert "set-cookie" not in file.headers
        assert list(stream) == [b"released\n"]


def test_source(site: testclient.TestClient, template: str) -> None:
    """Rejects missing, repeated or foreign navigation headers."""
    with members.ready(site, template + "/documents") as (path, stream):
        site.headers.clear()
        for header in members.FRAME:
            partial = members.FRAME.copy()
            value = partial.pop(header)
            for headers in (
                list(partial.items()),
                [*members.FRAME.items(), (header, value)],
            ):
                _refused(
                    site.get(path, headers=headers), 403, "request_not_allowed"
                )
        for header in (*members.FRAME, "origin", "host"):
            _refused(
                site.get(path, headers=members.FRAME | {header: "foreign"}),
                403,
                "request_not_allowed",
            )
        assert site.head(path, headers=members.FRAME).status_code != 200
        for invalid in (
            "bad",
            path.split("/")[-1].replace("-", ""),
            "00000000-0000-4000-8000-000000000000",
        ):
            _refused(
                site.get("/api/downloads/" + invalid, headers=members.FRAME),
                404,
                "attachment_unavailable",
            )
        for suffix in ("/", "/more"):
            _refused(
                site.get(path + suffix, headers=members.FRAME),
                404,
                "attachment_unavailable",
            )
        _refused(
            site.get(path, headers=members.FRAME | {"range": "bytes=0-12"}),
            404,
            "attachment_unavailable",
        )
        assert site.get(path, headers=members.FRAME).status_code == 200
        assert list(stream) == [b"released\n"]


def test_cookies(
    site: testclient.TestClient, template: str, issuer: provider.Provider
) -> None:
    """Another session cannot consume the file, even for the same user."""
    with members.ready(site, template + "/documents") as (path, stream):
        original = "__Host-session=" + site.cookies["__Host-session"]
        site.cookies.clear()
        for values in (
            [],
            ["__Host-session=bad"],
            [original, original],
            [original + "; " + original],
        ):
            headers = [
                *members.FRAME.items(),
                *(("cookie", value) for value in values),
            ]
            _refused(site.get(path, headers=headers), 401, "login_required")
        for subject in ("subject-1", "subject-2"):
            issuer.claims["sub"] = subject
            assert issuer.login(site) == "/"
            _refused(
                site.get(path, headers=members.FRAME),
                404,
                "attachment_unavailable",
            )
            assert site.get("/api/session").json()["person"]
        assert (
            site.get(
                path, headers=members.FRAME | {"cookie": original}
            ).status_code
            == 200
        )
        assert list(stream) == [b"released\n"]


def test_pdf(issuer: provider.Provider, data_directory: pathlib.Path) -> None:
    """Gives the browser the converted PDF alone."""
    with (
        converter_stand_in.Folders(1) as folders,
        testclient.TestClient(
            apps.create(data_directory, converter_folders=folders.paths),
            base_url=provider.ADDRESS,
            follow_redirects=False,
        ) as site,
        converter_stand_in.connected(folders.paths[0]),
    ):
        template = _upload(site, issuer)
        with members.ready(site, template + "/documents", _PDF) as (
            path,
            stream,
        ):
            file = site.get(path, headers=members.FRAME)
            assert file.headers["content-type"] == "application/pdf"
            assert file.headers["content-disposition"].endswith(".pdf")
            assert file.content == converter_stand_in.PDF
            assert list(stream) == [b"released\n"]


def test_stale_client(
    site: testclient.TestClient, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A client that waits for a binary POST gets only an expired status."""
    monkeypatch.setattr(downloads, "CLAIM_SECONDS", 0.1)
    with members.ready(site, template + "/documents") as (path, stream):
        assert list(stream) == [b"expired\n"]
        _refused(
            site.get(path, headers=members.FRAME), 404, "attachment_unavailable"
        )


@pytest.mark.usefixtures("two_places")
def test_disconnect(site: testclient.TestClient, template: str) -> None:
    """A caller that leaves the open stream can no longer claim its file."""
    ready: queue.SimpleQueue[str] = queue.SimpleQueue()
    gone = asyncio.Event()

    async def leave_once_ready(message: types.Message) -> None:
        line = message.get("body", b"")
        if line.startswith(b"ready "):
            ready.put(line.split()[1].decode())
            gone.set()

    assert site.portal
    # TestClient cancels a request it stops reading, and sends no disconnect.
    save = site.portal.start_task_soon(
        _post, site, template + "/documents", leave_once_ready, gone
    )
    path = "/api/downloads/" + ready.get(timeout=10)
    before_the_claim_expires = downloads.CLAIM_SECONDS / 2
    save.result(timeout=before_the_claim_expires)
    _refused(
        site.get(path, headers=members.FRAME), 404, "attachment_unavailable"
    )


@pytest.mark.usefixtures("two_places")
def test_logout(
    site: testclient.TestClient, template: str, issuer: provider.Provider
) -> None:
    """Logout ends both pending claims at once and frees their places."""
    url = template + "/documents"
    with (
        members.ready(site, url) as (first, one),
        members.ready(site, url) as (second, two),
    ):
        assert first != second
        cookie = "__Host-session=" + site.cookies["__Host-session"]
        assert site.post("/api/session/logout").status_code == 204
        start = time.monotonic()
        for path, stream in ((first, one), (second, two)):
            _refused(
                site.get(path, headers=members.FRAME | {"cookie": cookie}),
                401,
                "login_required",
            )
            assert list(stream) == [b"expired\n"]
        assert time.monotonic() - start < downloads.CLAIM_SECONDS / 3
        assert issuer.login(site) == "/"
        with members.ready(site, url), members.ready(site, url):
            pass


async def _post(
    site: testclient.TestClient,
    url: str,
    send: types.Send,
    gone: asyncio.Event | None = None,
) -> None:
    """Posts a save whose stream the test receives, and may leave."""
    requests: list[types.Message] = [
        {"type": "http.request", "body": json.dumps(members.ANSWERS).encode()}
    ]

    async def receive() -> types.Message:
        if requests:
            return requests.pop()
        await (gone or asyncio.Event()).wait()
        return {"type": "http.disconnect"}

    headers = {
        "origin": provider.ADDRESS,
        "x-document-account": site.headers["X-Document-Account"],
        "content-type": "application/json",
    }
    await site.app(members.scope(site, "POST", url, headers), receive, send)


def test_claim_once(site: testclient.TestClient, template: str) -> None:
    """A second claim gets nothing, even before the save's stream goes on."""
    ready: queue.SimpleQueue[str] = queue.SimpleQueue()
    resume = threading.Event()

    async def hold_first_line(message: types.Message) -> None:
        line = message.get("body", b"")
        if line.startswith(b"ready "):
            ready.put(line.split()[1].decode())
            await concurrency.run_in_threadpool(resume.wait, 10)

    assert site.portal
    save = site.portal.start_task_soon(
        _post, site, template + "/documents", hold_first_line
    )
    path = "/api/downloads/" + ready.get(timeout=10)
    assert site.get(path, headers=members.FRAME).status_code == 200
    _refused(
        site.get(path, headers=members.FRAME), 404, "attachment_unavailable"
    )
    resume.set()
    save.result(timeout=10)


@pytest.mark.usefixtures("two_places")
@pytest.mark.parametrize(
    "body",
    [{"answers": {}}, {"format": "txt", "answers": {}}],
    ids=["missing format", "invalid format"],
)
def test_body_outside_schema(
    site: testclient.TestClient, template: str, body: dict[str, object]
) -> None:
    """Gets 422 without a place, even when none is free."""
    url = template + "/documents"
    unknown = "/api/templates/00000000-0000-4000-8000-000000000000/documents"
    with members.ready(site, url), members.ready(site, url):
        for target in (url, unknown):
            _refused(site.post(target, json=body), 422, "invalid_request")


def test_expiry(
    site: testclient.TestClient,
    template: str,
    issuer: provider.Provider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Applies the full session lifetime at both admission and release."""
    url = template + "/documents"
    with members.ready(site, url) as (path, stream):
        site.headers["cookie"] = (
            "__Host-session=" + site.cookies["__Host-session"]
        )
        monkeypatch.setattr(time, "time", lambda: issuer.now + 43200)
        _refused(site.get(path, headers=members.FRAME), 401, "login_required")
        _refused(site.post(url, json=members.ANSWERS), 401, "login_required")
        assert list(stream) == [b"expired\n"]


def test_competing(site: testclient.TestClient, template: str) -> None:
    """Only one simultaneous GET can release the file."""
    with (
        members.ready(site, template + "/documents") as (path, stream),
        concurrent.futures.ThreadPoolExecutor(max_workers=2) as workers,
    ):
        requests = [
            workers.submit(site.get, path, headers=members.FRAME)
            for _ in range(2)
        ]
        winner, loser = sorted(
            (f.result() for f in requests), key=lambda r: r.status_code
        )
        assert winner.status_code == 200
        _refused(loser, 404, "attachment_unavailable")
        assert list(stream) == [b"released\n"]


@pytest.mark.usefixtures("two_places")
def test_capacity(site: testclient.TestClient, template: str) -> None:
    """Counts pending and claimed results until even a stalled transfer ends."""
    url = template + "/documents"
    with (
        members.ready(site, url) as (first, one),
        members.ready(site, url) as (_, two),
    ):
        with site.stream("GET", first, headers=members.FRAME) as transfer:
            assert transfer.status_code == 200
            assert list(one) == [b"released\n"]
            _refused(site.post(url, json=_PDF), 503, "server_busy")
        with members.ready(site, url):
            assert site.post("/api/session/logout").status_code == 204
            assert list(two) == [b"expired\n"]


_OWN = "You have too many downloads in progress. Try again when one finishes."
_EVERYONE = "Many documents are being made just now. Try again in a minute."


def _busy(site: testclient.TestClient, url: str, message: str) -> None:
    response = site.post(url, json=members.ANSWERS)
    _refused(response, 503, "server_busy")
    assert response.json()["message"] == message


def test_person_limit(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counts one person's saves across sessions, and nobody else's."""
    members.limit(monkeypatch, 2, 10)
    with members.started(data_directory) as site:
        url = _upload(site, issuer) + "/documents"
        with members.ready(site, url):
            members.sign_in(site, issuer)
            with members.ready(site, url):
                _busy(site, url, _OWN)
                members.sign_in(site, issuer, "subject-2")
                with members.ready(site, url):
                    pass


def test_overall_limit(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Says only that it is busy, after checking the person's own limit."""
    members.limit(monkeypatch, 2, 3)
    with members.started(data_directory) as site:
        url = _upload(site, issuer) + "/documents"
        with members.ready(site, url), members.ready(site, url):
            members.sign_in(site, issuer, "subject-2")
            with members.ready(site, url):
                members.sign_in(site, issuer, "subject-3")
                _busy(site, url, _EVERYONE)
                members.sign_in(site, issuer)
                _busy(site, url, _OWN)


def test_limits_above_twenty(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refuses at exactly the configured numbers, then frees every place."""
    members.limit(monkeypatch, 25, 30)
    monkeypatch.setattr(downloads, "CLAIM_SECONDS", 300)
    with members.started(data_directory) as site:
        url = _upload(site, issuer) + "/documents"
        with contextlib.ExitStack() as saves:
            for _ in range(25):
                saves.enter_context(members.ready(site, url))
            _busy(site, url, _OWN)
            members.sign_in(site, issuer, "subject-2")
            for _ in range(5):
                saves.enter_context(members.ready(site, url))
            _busy(site, url, _EVERYONE)
        with members.ready(site, url):
            members.sign_in(site, issuer)
            with members.ready(site, url):
                pass


def test_restart(
    issuer: provider.Provider, data_directory: pathlib.Path
) -> None:
    """A fresh server cannot honor an old cookie or pending claim."""
    with testclient.TestClient(
        apps.create(data_directory),
        base_url=provider.ADDRESS,
        follow_redirects=False,
    ) as site:
        template = _upload(site, issuer)
        cookie = "__Host-session=" + site.cookies["__Host-session"]
        with members.ready(site, template + "/documents") as (path, _):
            pass
    with testclient.TestClient(
        apps.create(data_directory),
        base_url=provider.ADDRESS,
        follow_redirects=False,
    ) as restarted:
        _refused(
            restarted.get(path, headers=members.FRAME | {"cookie": cookie}),
            401,
            "login_required",
        )
        assert issuer.login(restarted) == "/"
        _refused(
            restarted.get(path, headers=members.FRAME),
            404,
            "attachment_unavailable",
        )


def test_logs(
    site: testclient.TestClient, template: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Keeps private details out of server logs and status headers."""
    caplog.clear()
    with (
        caplog.at_level(logging.DEBUG),
        members.ready(site, template + "/documents") as (path, stream),
    ):
        file = site.get(path, headers=members.FRAME)
        assert list(stream) == [b"released\n"]
        logs = " ".join(
            record.getMessage()
            for record in caplog.records
            if not record.name.startswith("httpx")
        )
        for private in (
            "Private",
            "Sample Person",
            site.cookies["__Host-session"],
            site.headers["X-Document-Account"],
            path.rsplit("/", 1)[1],
        ):
            assert private not in logs
            assert private not in str(file.headers)


async def _fetch(
    site: testclient.TestClient, path: str, send: types.Send
) -> None:
    """Claims a file through a sender that the test controls."""

    async def receive() -> types.Message:
        return {"type": "http.request", "body": b""}

    await site.app(
        members.scope(site, "GET", path, members.FRAME), receive, send
    )


async def _stall(message: types.Message) -> None:
    if message["type"] == "http.response.start":
        assert message["status"] == 200
    else:
        await asyncio.Event().wait()


@pytest.mark.usefixtures("two_places")
def test_total_deadline(
    site: testclient.TestClient, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A reader inside the limit for each piece ends and frees its place."""
    assert attachment.TOTAL_SECONDS == 300
    monkeypatch.setattr(attachment, "TOTAL_SECONDS", 0.25)

    async def slowly(message: types.Message) -> None:
        del message
        await asyncio.sleep(0.1)

    url = template + "/documents"
    assert site.portal
    with members.ready(site, url) as (path, stream):
        transfer = site.portal.start_task_soon(_fetch, site, path, slowly)
        assert list(stream) == [b"released\n"]
        assert isinstance(transfer.exception(timeout=10), TimeoutError)
    with members.ready(site, url), members.ready(site, url):
        pass


def test_logout_after_claim(site: testclient.TestClient, template: str) -> None:
    """A claimed file arrives whole even if its session ends meanwhile."""
    started = threading.Event()
    resume = threading.Event()
    messages: list[types.Message] = []

    async def pause(message: types.Message) -> None:
        messages.append(message)
        started.set()
        await concurrency.run_in_threadpool(resume.wait, 10)

    assert site.portal
    with members.ready(site, template + "/documents") as (path, stream):
        transfer = site.portal.start_task_soon(_fetch, site, path, pause)
        assert started.wait(10)
        assert list(stream) == [b"released\n"]
        assert site.post("/api/session/logout").status_code == 204
        resume.set()
        transfer.result(timeout=10)
    length = int(dict(messages[0]["headers"])[b"content-length"])
    assert length == sum(len(m.get("body", b"")) for m in messages[1:])
    assert messages[-1] == {"type": "http.response.body", "body": b""}


@pytest.mark.usefixtures("two_places")
def test_stalled_send(
    site: testclient.TestClient, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A blocked body send times out and gives its place back."""
    assert downloads.SEND_SECONDS == 60
    monkeypatch.setattr(downloads, "SEND_SECONDS", 0.05)
    url = template + "/documents"
    assert site.portal
    with members.ready(site, url) as (path, stream):
        transfer = site.portal.start_task_soon(_fetch, site, path, _stall)
        assert list(stream) == [b"released\n"]
        assert isinstance(transfer.exception(timeout=3), TimeoutError)
        _refused(
            site.get(path, headers=members.FRAME), 404, "attachment_unavailable"
        )
    with members.ready(site, url), members.ready(site, url):
        pass


async def _hang_up(message: types.Message) -> None:
    if message["type"] == "http.response.body":
        raise OSError("made-up failure")


_HELD_BY_LIST_AND_ARGUMENT = 2


@pytest.mark.parametrize(
    "send", [_stall, _hang_up], ids=["stalled", "failed send"]
)
def test_abandoned_download_lets_go_of_the_file(
    site: testclient.TestClient,
    template: str,
    monkeypatch: pytest.MonkeyPatch,
    send: types.Send,
) -> None:
    """Freed at once: the cycle collector does not go by how much it holds."""
    monkeypatch.setattr(downloads, "SEND_SECONDS", 0.05)
    files: list[bytes] = []
    claim = downloads.Outputs.claim

    def keep(
        outputs: downloads.Outputs, identifier: str, owner: registry.Session
    ) -> tuple[downloads.Output, downloads.File] | None:
        claimed = claim(outputs, identifier, owner)
        if not claimed:
            return None
        more_than_one_piece = bytes(200_000)
        data = claimed[1].data + more_than_one_piece
        files.append(data)
        return claimed[0], dataclasses.replace(claimed[1], data=data)

    monkeypatch.setattr(downloads.Outputs, "claim", keep)
    assert site.portal
    gc.collect()
    gc.disable()
    try:
        with members.ready(site, template + "/documents") as (path, stream):
            transfer = site.portal.start_task_soon(_fetch, site, path, send)
            assert list(stream) == [b"released\n"]
            assert transfer.exception(timeout=5)
            del transfer
        assert sys.getrefcount(files[0]) == _HELD_BY_LIST_AND_ARGUMENT
    finally:
        gc.enable()


async def _take_nothing(message: types.Message) -> None:
    if message.get("body", b"").startswith(b"ready "):
        await asyncio.Event().wait()


def test_abandoned_status_lets_go_of_the_file(
    site: testclient.TestClient, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that nobody can claim is freed as soon as its stream ends."""
    monkeypatch.setattr(downloads, "CLAIM_SECONDS", 0.2)
    files: list[bytes] = []
    publish = downloads.Outputs.publish

    def keep(outputs: downloads.Outputs, output: downloads.Output) -> None:
        assert output.file
        files.append(output.file.data)
        publish(outputs, output)

    monkeypatch.setattr(downloads.Outputs, "publish", keep)
    assert site.portal
    gc.collect()
    gc.disable()
    try:
        url = template + "/documents"
        save = site.portal.start_task_soon(_post, site, url, _take_nothing)
        assert save.exception(timeout=10)
        del save
        assert sys.getrefcount(files[0]) == _HELD_BY_LIST_AND_ARGUMENT
    finally:
        gc.enable()


@pytest.mark.parametrize("line", [b"ready ", b"expired"])
def test_unread_status(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    line: bytes,
) -> None:
    """A caller that takes no status line in time loses its place."""
    members.limit(monkeypatch, 1, 1)
    monkeypatch.setattr(downloads, "CLAIM_SECONDS", 0.2)
    monkeypatch.setattr(downloads, "SEND_SECONDS", 0.05)

    async def never_take(message: types.Message) -> None:
        if message.get("body", b"").startswith(line):
            await asyncio.Event().wait()

    with members.started(data_directory) as site:
        url = _upload(site, issuer) + "/documents"
        assert site.portal
        save = site.portal.start_task_soon(_post, site, url, never_take)
        try:
            assert isinstance(save.exception(timeout=5), TimeoutError)
        finally:
            save.cancel()
        with members.ready(site, url):
            pass


def test_reserved_name(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """A Windows device name cannot become the suggested file name."""
    template = _upload(site, issuer, "NUL.docx")
    with members.ready(site, template + "/documents") as (path, stream):
        file = site.get(path, headers=members.FRAME)
        assert file.headers["content-disposition"].endswith("'_NUL.docx")
        assert list(stream) == [b"released\n"]


@pytest.mark.usefixtures("two_places")
def test_invalid_answers(site: testclient.TestClient, template: str) -> None:
    """Failed generation frees both places for fresh submissions."""
    url = template + "/documents"
    for _ in range(2):
        _refused(
            site.post(
                url, json={**members.ANSWERS, "answers": {"name:a": True}}
            ),
            422,
            "invalid_answers",
        )
    with members.ready(site, url), members.ready(site, url):
        pass
