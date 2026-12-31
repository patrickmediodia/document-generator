"""Tests a file that is missing or damaged, through the API."""

import pathlib

import documents
from fastapi import testclient
import pytest
import stores

from app.library import file_folder

_OTHER = documents.docx(documents.paragraph("{{b}}"))


def _uploaded(
    client: testclient.TestClient, content: bytes = stores.LETTER
) -> dict[str, object]:
    payload: object = stores.upload(client, content).json()
    assert isinstance(payload, dict)
    return {str(key): value for key, value in payload.items()}


def _fill(client: testclient.TestClient, identifier: object) -> int:
    return client.post(
        f"/api/templates/{identifier}/documents",
        json={"format": "word", "answers": {}},
    ).status_code


def test_one_damaged_file_leaves_the_rest_working(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks that only the request for that file fails, and is logged."""
    damaged = _uploaded(client)
    whole = _uploaded(client, _OTHER)
    sha256 = str(damaged["sha256"])
    stores.file_path(data_directory, sha256).write_bytes(b"other bytes")

    identifier = damaged["id"]
    refused = client.post(
        f"/api/templates/{identifier}/documents",
        json={"format": "word", "answers": {}},
    )
    assert refused.status_code == 500
    assert refused.json() == {
        "code": "template_file_damaged",
        "message": "The file of this template is missing or damaged. Upload"
        " the same file again to repair it, or ask the person who runs the app"
        " to restore it.",
    }
    assert _fill(client, whole["id"]) == 200
    assert client.get("/api/templates").status_code == 200
    assert client.get(f"/api/templates/{identifier}").status_code == 200
    assert sha256 in caplog.text


def test_uploading_again_repairs_and_keeps_the_template(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks that the ID, name and date stay."""
    first = _uploaded(client)
    path = stores.file_path(data_directory, str(first["sha256"]))
    path.unlink()

    again = stores.upload(client, filename="Another name.docx")

    assert again.status_code == 200
    assert again.json() == first
    assert path.read_bytes() == stores.LETTER
    assert _fill(client, first["id"]) == 200


def test_deleted_while_reading_is_not_found(
    client: testclient.TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a template that goes away between the look and the read."""
    identifier = _uploaded(client)["id"]
    read = file_folder.FileFolder.read

    def deleted_first(
        folder: file_folder.FileFolder, sha256: str, size: int
    ) -> bytes | None:
        monkeypatch.setattr(file_folder.FileFolder, "read", read)
        assert client.delete(f"/api/templates/{identifier}").status_code == 204
        removed = client.delete(f"/api/recycle-bin/{identifier}")
        assert removed.status_code == 204
        return read(folder, sha256, size)

    monkeypatch.setattr(file_folder.FileFolder, "read", deleted_first)

    assert _fill(client, identifier) == 404
