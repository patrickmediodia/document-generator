"""Tests authorization of all registered operations before parsing a body."""

import itertools
import pathlib
import time
from unittest import mock

import apps
import backups
import bins
import converter_stand_in
import fastapi
from fastapi import routing
from fastapi import testclient
import httpx2
import pytest
import stores

from app import api_models
from app import main
from app.library import gallery_reader
from app.processing import hourly
from app.processing import uploads
from authentication import provider


def _protected() -> list[tuple[str, str]]:
    public = {
        ("GET", "/api/health"),
        ("GET", "/api/session"),
        ("GET", "/api/session/login"),
        ("GET", "/api/session/callback"),
        ("POST", "/api/session/backchannel-logout"),
        ("POST", "/api/session/logout"),
    }
    return [
        (method, route.path_format.replace("{template_id}", "bad-id"))
        for route in routing.iter_route_contexts(main.app.routes)
        if isinstance(route.original_route, routing.APIRoute)
        and route.path_format
        for method in route.methods or ()
        if (method, route.path_format) not in public
    ]


def test_no_session(site: testclient.TestClient) -> None:
    """Only named public operations may run without a session."""
    site.headers["Origin"] = provider.ADDRESS
    site.headers["X-Document-Account"] = "a" * 64
    assert len(_protected()) == 11
    site.headers.update(
        {
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-dest": "iframe",
        }
    )
    for method, path in _protected():
        response = site.request(method, path, content=b"bad")
        assert response.status_code == 401
        assert (
            api_models.ErrorResponse.model_validate_json(
                response.content
            ).code.value
            == "login_required"
        )
    assert site.post("/api/session/logout").status_code == 204
    assert (
        site.get("/api/health", headers={"host": "localhost"}).status_code
        == 200
    )


def test_sources(site: testclient.TestClient) -> None:
    """Requires the public host and a consistent browser source."""
    for host, origin, fetch in itertools.product(
        ["app.example.org", "localhost", "other.example.org"],
        [None, provider.ADDRESS, "https://other.example.org", "null"],
        [None, "same-origin", "same-site", "cross-site", "none"],
    ):
        headers = {"host": host}
        if origin:
            headers["Origin"] = origin
        if fetch:
            headers["Sec-Fetch-Site"] = fetch
        correct = host == "app.example.org"
        allowed = (
            correct
            and bool(origin or fetch)
            and origin in (None, provider.ADDRESS)
            and fetch in (None, "same-origin")
        )
        assert site.get("/api/session", headers=headers).status_code == (
            200 if correct else 403
        )
        assert site.post(
            "/api/session/logout", headers=headers
        ).status_code == (204 if allowed else 403)
    for path in ("/", "/openapi.json", "/assets/main.js"):
        assert site.get(path, headers={"host": "localhost"}).status_code == 403


def _person(site: testclient.TestClient) -> api_models.Person:
    response = site.get("/api/session")
    assert response.headers["cache-control"] == "no-store"
    session = api_models.Session.model_validate_json(response.content)
    assert session.person
    return session.person


def test_account(
    site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Checks every account header against the cookie on that very request."""
    assert issuer.login(site) == "/"
    first = _person(site)
    issuer.claims["sub"] = "subject-2"
    assert issuer.login(site) == "/"
    second = _person(site)
    assert first.name == second.name and first.account_tag != second.account_tag
    site.headers["Origin"] = provider.ADDRESS
    tag = ("X-Document-Account", second.account_tag)
    for method, path in [*_protected(), ("POST", "/api/session/logout")]:
        if path.startswith("/api/downloads/"):
            continue
        for headers in (
            [],
            [tag, tag],
            [(tag[0], "malformed")],
            [(tag[0], first.account_tag)],
        ):
            response = site.request(
                method, path, headers=headers, content=b"invalid"
            )
            assert response.status_code == 403
            assert response.headers["connection"] == "close"
            assert response.json()["code"] == "account_changed"
            assert response.json()["message"] == (
                "You are signed in with a different account. Reload the page."
            )
            assert _person(site) == second
        response = site.request(method, path, headers=[tag])
        assert response.status_code in (200, 204, 422)
    assert site.get("/api/session").json()["person"] is None


def test_before_body(
    site: testclient.TestClient,
    issuer: provider.Provider,
    folders: backups.Folders,
) -> None:
    """Refuses changes after a namesake signs in."""
    assert issuer.login(site) == "/"
    old = _person(site)
    site.headers.update(
        {"origin": provider.ADDRESS, "X-Document-Account": old.account_tag}
    )
    stored = api_models.Template.model_validate_json(
        stores.upload(site).content
    )
    assert issuer.login(site) == "/"
    issuer.claims["sub"] = "subject-2"
    assert issuer.login(site) == "/"
    new = _person(site)
    assert old.account_tag != new.account_tag
    assert site.delete(f"/api/templates/{stored.id}").status_code == 403
    response = site.post(
        f"/api/templates/{stored.id}/documents",
        json={"format": "word", "answers": {"a": "private-answer"}},
    )
    assert (
        response.status_code == 403
        and response.headers["connection"] == "close"
    )
    assert stores.upload(site, stores.LETTER, "new.docx").status_code == 403
    site.headers["X-Document-Account"] = new.account_tag
    templates = api_models.TemplateList.model_validate_json(
        site.get("/api/templates").content
    )
    assert [entry.id for entry in templates.templates] == [stored.id]
    copy = folders.backup / "copies" / (folders.save() + ".sqlite3")
    data = copy.read_bytes()
    assert provider.ISSUER.encode() in data and b"subject-1" in data
    for value in (
        old.account_tag,
        new.account_tag,
        "subject-2",
        issuer.token,
        "private-answer",
    ):
        assert value.encode() not in data


def test_hourly(
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counts a recycle bin day after the browser signs out."""
    monkeypatch.setattr(hourly, "SECONDS", 0.03)
    clock = bins.Clock()
    with testclient.TestClient(
        apps.create(data_directory, clock),
        base_url=provider.ADDRESS,
        follow_redirects=False,
    ) as site:
        assert issuer.login(site) == "/"
        site.headers.update(
            {
                "origin": provider.ADDRESS,
                "X-Document-Account": _person(site).account_tag,
            }
        )
        stored = api_models.Template.model_validate_json(
            stores.upload(site).content
        )
        assert site.delete(f"/api/templates/{stored.id}").status_code == 204
        assert site.post("/api/session/logout").status_code == 204
        clock.pass_days(1)
        deadline = time.monotonic() + 5
        while (
            bins.of(stores.store(data_directory), clock).entries()[0].days_left
            == 30
        ):
            assert time.monotonic() < deadline
            time.sleep(0.02)


@pytest.mark.usefixtures("issuer")
def test_missing_installation(data_directory: pathlib.Path) -> None:
    """Fails closed if the ASGI server omits the installation state."""
    with testclient.TestClient(
        apps.create(data_directory),
        base_url="http://localhost",
        raise_server_exceptions=False,
    ) as client:
        # Keep the library running so it could answer if the guard let it.
        del client.app_state["installation"]
        for method, path in _protected():
            response = client.request(method, path, content=b"bad")
            assert response.status_code == 500
            assert response.headers["cache-control"] == "no-store"


def _denied(response: httpx2.Response, status: int, code: str) -> None:
    assert response.status_code == status
    error = api_models.ErrorResponse.model_validate_json(response.content)
    assert error.code.value == code
    assert error.same_name is None
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert "content-disposition" not in response.headers
    assert "etag" not in response.headers


@pytest.mark.parametrize("route", ["preview", "thumbnail"])
def test_refused_before_lookup(
    route: str, site: testclient.TestClient, issuer: provider.Provider
) -> None:
    """Refuses a stored read before validation and lookup."""
    invalid = f"/api/templates/bad-id/{route}"
    marker = {f"X-{route}": "1"}
    attempts = (
        marker,
        {**marker, "Range": "bytes=1-"},
        {**marker, "X-Preview-Check": '"tag"'},
    )
    for headers in attempts:
        foreign = {**headers, "origin": "https://other.example.org"}
        _denied(site.get(invalid, headers=foreign), 403, "request_not_allowed")
        _denied(site.get(invalid, headers=headers), 401, "login_required")
    assert issuer.login(site) == "/"
    site.headers["Origin"] = provider.ADDRESS
    account = _person(site).account_tag
    site.headers["X-Document-Account"] = account
    saved = api_models.Template.model_validate_json(stores.upload(site).content)
    path = f"/api/templates/{saved.id}/{route}"
    with mock.patch.object(gallery_reader.Reader, "pin") as lookup:
        del site.headers["X-Document-Account"]
        tag = ("X-Document-Account", account)
        for headers in attempts:
            foreign = {**headers, "origin": "https://other.example.org"}
            _denied(site.get(path, headers=foreign), 403, "request_not_allowed")
            for wrong in (
                [],
                [tag, tag],
                [(tag[0], "malformed")],
                [(tag[0], "0" * 64)],
            ):
                _denied(
                    site.get(path, headers=[*headers.items(), *wrong]),
                    403,
                    "account_changed",
                )
        site.headers["X-Document-Account"] = account
        with mock.patch.object(time, "time", return_value=issuer.now + 86400):
            for headers in attempts:
                _denied(site.get(path, headers=headers), 401, "login_required")
        assert site.post("/api/session/logout").status_code == 204
        for headers in attempts:
            _denied(site.get(path, headers=headers), 401, "login_required")
        lookup.assert_not_called()


def _claimed(site: testclient.TestClient, path: str, choice: str) -> bytes:
    body = {"format": choice, "answers": {}}
    with site.stream("POST", path, json=body) as response:
        assert response.status_code == 200
        stream = response.iter_bytes()
        ready, identifier = next(stream).split()
        assert ready == b"ready"
        file = site.get(
            "/api/downloads/" + identifier.decode(),
            headers={
                "sec-fetch-site": "same-origin",
                "sec-fetch-mode": "navigate",
                "sec-fetch-dest": "iframe",
            },
        )
        assert list(stream) == [b"released\n"]
    return file.content


def test_guarded_saves(
    data_directory: pathlib.Path, issuer: provider.Provider
) -> None:
    """Only authorized requests reach the guarded reader and parser."""
    with converter_stand_in.Folders(1) as folders:
        app = apps.create(data_directory, converter_folders=folders.paths)
        with testclient.TestClient(
            app, base_url=provider.ADDRESS, follow_redirects=False
        ) as site:
            site.headers["Origin"] = provider.ADDRESS
            assert issuer.login(site) == "/"
            tag = _person(site).account_tag
            site.headers["X-Document-Account"] = tag
            template = api_models.Template.model_validate_json(
                stores.upload(site).content
            )
            path = f"/api/templates/{template.id}/documents"
            with (
                converter_stand_in.converting(folders.paths[0]),
                mock.patch.object(
                    uploads, "read_within", wraps=uploads.read_within
                ) as reader,
                mock.patch.object(
                    fastapi.Request,
                    "json",
                    autospec=True,
                    side_effect=fastapi.Request.json,
                ) as parser,
            ):
                converter_stand_in.wait_for_converter(site)
                reader.reset_mock()
                parser.reset_mock()
                for choice, start in (("word", b"PK"), ("pdf", b"%PDF")):
                    assert _claimed(site, path, choice).startswith(start)
                assert reader.call_count == parser.call_count == 2
                del site.headers["X-Document-Account"]
                header = ("X-Document-Account", tag)
                for headers in (
                    [],
                    [header, header],
                    [(header[0], "bad")],
                    [(header[0], "0" * 64)],
                    [header, ("origin", "https://other.example.org")],
                ):
                    assert (
                        site.post(
                            path, headers=headers, content=b"!"
                        ).status_code
                        == 403
                    )
                with mock.patch.object(
                    time, "time", return_value=issuer.now + 86400
                ):
                    assert (
                        site.post(
                            path, headers=[header], content=b"!"
                        ).status_code
                        == 401
                    )
                    assert (
                        site.get(
                            path.replace("/documents", "/preview"),
                            headers=[header],
                        ).status_code
                        == 401
                    )
                assert (
                    site.post(path, headers=[header], content=b"!").status_code
                    == 401
                )
                assert reader.call_count == parser.call_count == 2
