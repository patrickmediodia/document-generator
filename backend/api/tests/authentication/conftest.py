"""Starts a server with an isolated account key and a synthetic provider."""

from collections.abc import Iterator
import pathlib
import secrets

import apps
from fastapi import testclient
import httpx2
import pytest

from authentication import provider


@pytest.fixture(name="issuer")
def _issuer(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> provider.Provider:
    key = tmp_path / "account-key"
    key.write_bytes(secrets.token_bytes(32))
    client_file = tmp_path / "secret"
    client_file.write_text("made-up-client-secret")
    for name, value in {
        "PUBLIC_ADDRESS": provider.ADDRESS,
        "SIGN_IN_ISSUER": provider.ISSUER,
        "SIGN_IN_CLIENT_ID": "app",
        "SIGN_IN_SECRET_FILE": str(client_file),
        "ACCOUNT_KEY_FILE": str(key),
        "SIGN_IN_GROUP": "staff",
        "SIGN_IN_ADMIN_GROUP": "admins",
    }.items():
        monkeypatch.setenv("DOCGEN_" + name, value)
    issuer = provider.Provider()

    transport = httpx2.MockTransport(issuer.respond)
    monkeypatch.setattr(
        httpx2.AsyncClient, "_transport_for_url", lambda *_: transport
    )
    return issuer


@pytest.fixture(name="site")
def _site(
    issuer: provider.Provider, data_directory: pathlib.Path
) -> Iterator[testclient.TestClient]:
    assert issuer
    with testclient.TestClient(
        apps.create(data_directory),
        base_url=provider.ADDRESS,
        follow_redirects=False,
    ) as client:
        yield client
