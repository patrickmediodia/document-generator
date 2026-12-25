"""Tests serving the built frontend beside the API."""

import pathlib

from fastapi import testclient
import pytest

from app import config
from app import main

PAGE = "<!doctype html><title>Documents Generator</title>"
SCRIPT = "console.log('built');"


@pytest.fixture(name="build_directory")
def _build_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    """Writes a folder laid out like the output of the frontend build.

    Returns:
        The folder.
    """
    directory = tmp_path / "dist"
    (directory / "assets").mkdir(parents=True)
    (directory / "index.html").write_text(PAGE, encoding="utf-8")
    (directory / "assets" / "app.js").write_text(SCRIPT, encoding="utf-8")
    return directory


@pytest.mark.parametrize(
    ("path", "content_type", "body"),
    [
        ("/", "text/html", PAGE),
        ("/assets/app.js", "text/javascript", SCRIPT),
    ],
)
def test_serves_the_page_and_its_script(
    build_directory: pathlib.Path, path: str, content_type: str, body: str
) -> None:
    """Checks that each file of the build arrives with its type."""
    client = testclient.TestClient(main.create_app(build_directory))

    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)
    assert response.text == body


@pytest.mark.parametrize(
    "path",
    [
        "/nope",
        "/api/nope",
        "/%2e%2e/secret.txt",
        "/assets/..%2F..%2Fsecret.txt",
    ],
)
def test_unknown_paths_are_not_found(
    build_directory: pathlib.Path, path: str
) -> None:
    """Checks that neither the page nor a file outside the build is served."""
    (build_directory.parent / "secret.txt").write_text("no", encoding="utf-8")
    client = testclient.TestClient(main.create_app(build_directory))

    # A browser asks for a page like this when someone opens an address.
    response = client.get(path, headers={"accept": "text/html"})

    assert response.status_code == 404


def test_missing_folder_stops_startup(tmp_path: pathlib.Path) -> None:
    """Checks that creating the application fails and names the folder."""
    with pytest.raises(RuntimeError, match=r"'.*not-built' does not exist"):
        main.create_app(tmp_path / "not-built")


def test_without_a_folder_there_is_only_the_api(
    build_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that a build lying nearby is not served unless it is named."""
    monkeypatch.chdir(build_directory.parent)
    client = testclient.TestClient(main.create_app())

    response = client.get("/")

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("value", "directory"),
    [(None, None), ("", None), ("dist", pathlib.Path("dist"))],
)
def test_reads_the_folder_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    directory: pathlib.Path | None,
) -> None:
    """Checks that only a named folder is served."""
    if value is None:
        monkeypatch.delenv("DOCGEN_FRONTEND_DIR", raising=False)
    else:
        monkeypatch.setenv("DOCGEN_FRONTEND_DIR", value)

    assert config.read_frontend_directory() == directory
