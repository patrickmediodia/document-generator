"""Checks when the server can start and what it tells its operator."""

import pathlib

import apps
import backups
from fastapi import testclient
import pydantic
import pytest
import stores

from app import errors


@pytest.mark.parametrize(
    "name",
    [
        "PUBLIC_ADDRESS",
        "SIGN_IN_ISSUER",
        "SIGN_IN_CLIENT_ID",
        "SIGN_IN_SECRET_FILE",
        "ACCOUNT_KEY_FILE",
        "SIGN_IN_GROUP",
        "SIGN_IN_ADMIN_GROUP",
        "SIGN_IN_SCOPES",
        "SIGN_IN_CHOOSER",
    ],
)
def test_one_requires_the_rest(
    name: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that even a lone optional setting enables validation."""
    monkeypatch.setenv("DOCGEN_" + name, "partial")
    with (
        pytest.raises(errors.StartError, match="DOCGEN_PUBLIC_ADDRESS"),
        testclient.TestClient(apps.create(tmp_path)),
    ):
        pytest.fail("Incomplete settings let the server start")


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("PUBLIC_ADDRESS", "http://app.example.org"),
        ("PUBLIC_ADDRESS", "https://app.example.org/path"),
        ("PUBLIC_ADDRESS", "https://app.example.org?query"),
        ("PUBLIC_ADDRESS", "https://user@app.example.org"),
        ("SIGN_IN_ISSUER", "https://login.example.org/#x"),
        ("SIGN_IN_ISSUER", "http://login.example.org/"),
        ("SIGN_IN_CLIENT_ID", ""),
        ("SIGN_IN_SECRET_FILE", "missing-file"),
        ("SIGN_IN_ADMIN_GROUP", " "),
        ("SIGN_IN_GROUP", ""),
        ("SIGN_IN_SCOPES", "profile"),
        ("ACCOUNT_KEY_FILE", None),
        ("ACCOUNT_KEY_FILE", "missing-file"),
    ],
)
@pytest.mark.usefixtures("issuer")
def test_invalid_setting(
    name: str,
    value: str | None,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Names the broken setting before serving any requests."""
    if value is None:
        monkeypatch.delenv("DOCGEN_" + name)
    else:
        monkeypatch.setenv("DOCGEN_" + name, value)
    with (
        pytest.raises(errors.StartError, match="DOCGEN_" + name),
        testclient.TestClient(apps.create(tmp_path)),
    ):
        pytest.fail("Invalid sign-in setting")


@pytest.mark.usefixtures("issuer")
def test_key_and_backup(
    folders: backups.Folders, tmp_path: pathlib.Path
) -> None:
    """Checks backup with enabled and broken settings."""
    backups.add(folders.data, stores.LETTER)
    assert folders.save()
    for size in (0, 31, 33):
        (tmp_path / "account-key").write_bytes(bytes(size))
        with (
            pytest.raises(errors.StartError, match="DOCGEN_ACCOUNT_KEY_FILE"),
            testclient.TestClient(apps.create(folders.data)),
        ):
            pytest.fail("Invalid key")
    assert folders.save()


@pytest.mark.parametrize(
    ("address", "origin"),
    [
        ("https://app.example.org:443", "https://app.example.org"),
        ("http://localhost:80", "http://localhost"),
        ("https://app.example.org:8443", "https://app.example.org:8443"),
    ],
)
@pytest.mark.usefixtures("issuer")
def test_public_port(
    address: str,
    origin: str,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Accepts the Host and Origin a browser sends at the public address."""
    monkeypatch.setenv("DOCGEN_PUBLIC_ADDRESS", address)
    with testclient.TestClient(apps.create(tmp_path), base_url=origin) as site:
        assert site.get("/api/session").status_code == 200
        logout = site.post("/api/session/logout", headers={"origin": origin})
        assert logout.status_code == 204


def _limits(
    monkeypatch: pytest.MonkeyPatch, per_person: str | None, overall: str | None
) -> None:
    for name, value in (("_PER_PERSON", per_person), ("", overall)):
        if value is not None:
            monkeypatch.setenv("DOCGEN_SIGNED_IN_TRANSFERS" + name, value)


@pytest.mark.parametrize(
    ("per_person", "overall"),
    [("3", "2"), (None, "4"), ("21", None)],
    ids=["above", "default person above", "above default overall"],
)
@pytest.mark.usefixtures("issuer")
def test_personal_limit_above_overall(
    per_person: str | None,
    overall: str | None,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Stops a signed-in installation and names both transfer limits."""
    _limits(monkeypatch, per_person, overall)
    with (
        pytest.raises(
            errors.StartError,
            match=r"DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON .* above "
            r"DOCGEN_SIGNED_IN_TRANSFERS\b",
        ),
        testclient.TestClient(apps.create(tmp_path)),
    ):
        pytest.fail("A person may have more transfers than everyone")


@pytest.mark.parametrize("name", ["_PER_PERSON", ""])
@pytest.mark.parametrize("value", ["0", "-1", "1.5", "many"])
@pytest.mark.usefixtures("issuer")
def test_wrong_transfer_limit(
    name: str,
    value: str,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Names a limit that is not a whole number of at least 1."""
    setting = "DOCGEN_SIGNED_IN_TRANSFERS" + name
    monkeypatch.setenv(setting, value)
    with (
        pytest.raises(pydantic.ValidationError, match=setting + r"\n"),
        testclient.TestClient(apps.create(tmp_path)),
    ):
        pytest.fail("A wrong transfer limit let the server start")


@pytest.mark.usefixtures("issuer")
def test_defaults_on_a_smaller_server(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ties neither default to the app's memory."""
    monkeypatch.setenv("DOCGEN_APP_MEMORY_GIB", "5")
    with testclient.TestClient(apps.create(tmp_path)) as client:
        assert client.app_state["installation"]


def test_limits_without_sign_in(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Does not compare the limits of an installation without sign-in."""
    _limits(monkeypatch, "3", "2")
    with testclient.TestClient(apps.create(tmp_path)) as client:
        assert client.get("/api/health").status_code == 200


@pytest.mark.parametrize("value", ["", "other", "true", "Authentik"])
@pytest.mark.usefixtures("issuer")
def test_unknown_chooser(
    value: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Starts only with the one chooser that is supported."""
    monkeypatch.setenv("DOCGEN_SIGN_IN_CHOOSER", value)
    with (
        pytest.raises(errors.StartError, match="DOCGEN_SIGN_IN_CHOOSER"),
        testclient.TestClient(apps.create(tmp_path)),
    ):
        pytest.fail("An unsupported chooser let the server start")
