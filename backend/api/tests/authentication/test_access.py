"""Tests authorization of all registered operations before parsing a body."""

import itertools
import pathlib
import time

import apps
import backups
import bins
from fastapi import routing
from fastapi import testclient
import pytest
import stores

from app import api_models
from app import main
from app.processing import hourly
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
        json={"answers": {"a": "private-answer"}},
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
