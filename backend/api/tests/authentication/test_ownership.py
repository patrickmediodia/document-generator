"""Checks uploader identity and delete rights through the signed-in API."""

import pathlib

import backups
import bins
import documents
from fastapi import testclient
import pytest
import stores

from app import api_models
from authentication import provider


def _login(site: testclient.TestClient, issuer: provider.Provider) -> None:
    assert issuer.login(site) == "/"
    person = api_models.Session.model_validate_json(
        site.get("/api/session").content
    ).person
    assert person
    site.headers.update(
        {"origin": provider.ADDRESS, "X-Document-Account": person.account_tag}
    )


def test_upload(
    site: testclient.TestClient,
    issuer: provider.Provider,
    folders: backups.Folders,
) -> None:
    """A first upload stores only the uploader, and a later login updates it."""
    _login(site, issuer)
    people = "SELECT issuer, subject, name FROM people"
    assert not stores.query(folders.data, people)
    stored = api_models.Template.model_validate_json(
        stores.upload(site).content
    )
    assert stored.uploaded_by == "Sample Person" and stored.may_delete
    issuer.claims["name"] = "New name"
    _login(site, issuer)
    assert stores.query(folders.data, people) == [
        (provider.ISSUER, "subject-1", "New name")
    ]
    response = site.get(f"/api/templates/{stored.id}")
    assert b"subject-1" not in response.content
    assert provider.ISSUER.encode() not in response.content
    current = api_models.Template.model_validate_json(response.content)
    assert current.uploaded_by == "New name" and current.may_delete
    assert folders.run("check", folders.save()).code == 0


def _change_user(
    issuer: provider.Provider, data_directory: pathlib.Path, role: str
) -> None:
    if role == "other issuer":
        stores.query(
            data_directory,
            "UPDATE people SET issuer = 'https://old.example.org'",
        )
    if role == "unowned":
        stores.query(data_directory, "UPDATE templates SET uploaded_by = NULL")
        stores.query(data_directory, "DELETE FROM people")
    if role in {"admin", "namesake"}:
        issuer.claims["sub"] = "another"
    if role == "admin":
        issuer.claims["groups"] = ["admins", "staff"]


def _gallery(site: testclient.TestClient, gallery: str, role: str) -> None:
    allowed = role in {"owner", "admin"}
    entry = api_models.TemplateList.model_validate_json(
        site.get("/api/templates").content
    ).templates[0]
    assert entry.may_delete is allowed
    assert entry.uploaded_by == (None if role == "unowned" else "Sample Person")
    assert (
        api_models.Template.model_validate_json(
            site.get(gallery).content
        ).may_delete
        is allowed
    )
    assert (
        api_models.Template.model_validate_json(
            stores.upload(site).content
        ).may_delete
        is allowed
    )


def _denied(site: testclient.TestClient, path: str) -> None:
    denied = site.delete(path)
    assert denied.status_code == 403
    error = api_models.ErrorResponse.model_validate_json(denied.content)
    assert error.code == api_models.ErrorCode.NOT_PERMITTED


def _bin(site: testclient.TestClient, bin_path: str, role: str) -> None:
    allowed = role in {"owner", "admin"}
    name = None if role == "unowned" else "Sample Person"
    deleted = api_models.RecycleBin.model_validate_json(
        site.get("/api/recycle-bin").content
    ).templates[0]
    assert deleted.may_delete is allowed
    assert deleted.uploaded_by == name
    duplicate = api_models.StoredTemplate.model_validate_json(
        stores.upload(site).content
    )
    assert duplicate.may_delete is allowed and duplicate.uploaded_by == name
    if not allowed:
        _denied(site, bin_path)
    restored = api_models.Template.model_validate_json(
        site.post(bin_path + "/restore").content
    )
    assert restored.may_delete is allowed and restored.uploaded_by == name


@pytest.mark.parametrize(
    "role", ["owner", "admin", "namesake", "other issuer", "unowned"]
)
def test_delete_rights(
    site: testclient.TestClient,
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    role: str,
) -> None:
    """Applies one rule to both lists, duplicates, restore and both deletes."""
    _login(site, issuer)
    template = api_models.Template.model_validate_json(
        stores.upload(site).content
    )
    allowed = role in {"owner", "admin"}
    _change_user(issuer, data_directory, role)
    _login(site, issuer)
    gallery = f"/api/templates/{template.id}"
    bin_path = f"/api/recycle-bin/{template.id}"
    _gallery(site, gallery, role)
    original = issuer.claims.copy()
    if not allowed:
        _denied(site, gallery)
        assert site.get(gallery).status_code == 200
        issuer.claims["groups"] = ["staff", "admins"]
        _login(site, issuer)
    assert site.delete(gallery).status_code == 204
    issuer.claims = original.copy()
    _login(site, issuer)
    _bin(site, bin_path, role)
    if not allowed:
        issuer.claims["groups"] = ["staff", "admins"]
        _login(site, issuer)
    assert site.delete(gallery).status_code == 204
    assert site.delete(bin_path).status_code == 204
    assert not stores.query(data_directory, "SELECT id FROM people")


def test_last_template(
    site: testclient.TestClient,
    issuer: provider.Provider,
    data_directory: pathlib.Path,
) -> None:
    """The uploader stays until the last template expires."""
    _login(site, issuer)
    for content in [
        stores.LETTER,
        documents.docx(documents.paragraph("{{second}}")),
    ]:
        template = api_models.Template.model_validate_json(
            stores.upload(site, content).content
        )
        assert site.delete(f"/api/templates/{template.id}").status_code == 204
    assert site.delete(f"/api/recycle-bin/{template.id}").status_code == 204
    people = "SELECT subject FROM people"
    assert stores.query(data_directory, people) == [("subject-1",)]
    stores.query(
        data_directory,
        "UPDATE templates SET bin_days = 30, bin_day_counted = '2026-11-30'",
    )
    bins.day_count(data_directory, bins.Clock()).run()
    assert not stores.query(data_directory, people)


def test_name_update_failure(
    site: testclient.TestClient,
    issuer: provider.Provider,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failed name change ends sign-in without leaking a name."""
    _login(site, issuer)
    assert stores.upload(site).status_code == 201
    stores.query(
        data_directory,
        "CREATE TRIGGER refuse BEFORE UPDATE ON people"
        " BEGIN SELECT RAISE(ABORT, 'private'); END",
    )
    issuer.claims["name"] = "Changed Name"
    assert issuer.login(site) == "/?sign_in=unavailable"
    assert site.get("/api/session").json() == {"sign_in": True, "person": None}
    assert "Changed Name" not in caplog.text
    assert "Sample Person" not in caplog.text
    assert "private" not in caplog.text
