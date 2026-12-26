"""Tests the application's storage through its API and settings."""

from concurrent import futures
import pathlib
import shutil

import documents
from fastapi import testclient
import pytest
import stores

from app import config

LETTER = stores.LETTER


def _client(directory: pathlib.Path) -> testclient.TestClient:
    return stores.client(directory)


def _upload(client: testclient.TestClient, content: bytes = LETTER) -> int:
    return stores.upload(client, content).status_code


def test_parallel_uploads_are_all_stored(
    client: testclient.TestClient,
) -> None:
    """Checks concurrent requests."""
    contents = [
        documents.docx(documents.paragraph("{{a}}", str(number)))
        for number in range(40)
    ]
    with futures.ThreadPoolExecutor(12) as pool:
        statuses = list(pool.map(lambda each: _upload(client, each), contents))

    assert statuses == [201] * 40
    payload: object = client.get("/api/templates").json()
    assert isinstance(payload, dict)
    assert len(payload["templates"]) == 40


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/templates"),
        ("GET", "/api/templates/00000000-0000-4000-8000-000000000000"),
        ("DELETE", "/api/templates/00000000-0000-4000-8000-000000000000"),
    ],
)
def test_an_unusable_store_is_unavailable_until_it_returns(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    method: str,
    path: str,
) -> None:
    """Checks a missing data directory."""
    moved = data_directory.with_name("moved")
    shutil.move(data_directory, moved)

    response = client.request(method, path)

    assert response.status_code == 503
    payload: object = response.json()
    assert isinstance(payload, dict)
    assert payload["code"] == "storage_unavailable"
    assert not data_directory.exists()
    assert _upload(client) == 503

    shutil.move(moved, data_directory)
    assert client.request(method, path).status_code != 503


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, pathlib.Path(config.__file__).resolve().parents[2] / "data"),
        ("", pathlib.Path(config.__file__).resolve().parents[2] / "data"),
        ("/srv/templates", pathlib.Path("/srv/templates")),
    ],
)
def test_the_environment_names_the_data_directory(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    expected: pathlib.Path,
) -> None:
    """Checks DOCGEN_DATA_DIR and its default."""
    monkeypatch.delenv("DOCGEN_DATA_DIR", raising=False)
    if value is not None:
        monkeypatch.setenv("DOCGEN_DATA_DIR", value)

    assert config.read_settings().data_directory == expected


def test_each_application_has_its_own_store(tmp_path: pathlib.Path) -> None:
    """Checks that two running applications share nothing."""
    with _client(tmp_path / "one") as one, _client(tmp_path / "two") as two:
        assert _upload(one) == 201
        payload: object = two.get("/api/templates").json()

    assert payload == {"templates": []}
