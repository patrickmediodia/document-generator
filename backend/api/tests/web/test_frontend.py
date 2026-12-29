"""Tests serving the built frontend beside the API."""

import pathlib

import builds
from fastapi import testclient
import pytest

from app import config
from app import main


@pytest.mark.parametrize(
    ("path", "content_type", "body"),
    [
        ("/", "text/html", builds.PAGE),
        ("/assets/app.js", "text/javascript", builds.SCRIPT),
    ],
)
def test_serves_the_page_and_its_script(
    build_directory: pathlib.Path, path: str, content_type: str, body: str
) -> None:
    """Checks that each file of the build arrives with its type."""
    with testclient.TestClient(main.create_app(build_directory)) as client:
        response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)
    assert response.text == body


@pytest.mark.parametrize(
    "path",
    [
        "/api",
        "/assets/gone.js",
        "/api/nope",
        "/assets/..%2Findex.html",
        "/assets/..%2F..%2Fsecret.txt",
    ],
)
def test_unknown_paths_are_not_found(
    build_directory: pathlib.Path, path: str
) -> None:
    """Checks that neither the page nor a file outside the build is served."""
    (build_directory.parent / "secret.txt").write_text("no", encoding="utf-8")
    with testclient.TestClient(main.create_app(build_directory)) as client:
        # A browser asks for a page like this when someone opens an address.
        response = client.get(path, headers={"accept": "text/html"})

    assert response.status_code == 404


@pytest.mark.parametrize("accept", ["text/html", "*/*"])
def test_api_routing(build_directory: pathlib.Path, accept: str) -> None:
    """Checks that the page leaves method errors and redirects to the API."""
    with testclient.TestClient(
        main.create_app(build_directory), headers={"accept": accept}
    ) as client:
        assert client.get("/api/templates/id/documents").status_code == 405
        assert (
            client.get("/api/health/", follow_redirects=False).status_code
            == 307
        )


def test_missing_folder_stops_startup(tmp_path: pathlib.Path) -> None:
    """Checks that creating the application fails and names the folder."""
    with pytest.raises(RuntimeError, match=r"'.*not-built' does not exist"):
        main.create_app(tmp_path / "not-built")


def test_folder_without_a_page_stops_startup(tmp_path: pathlib.Path) -> None:
    """Checks that an empty folder is refused and the message names it."""
    (tmp_path / "empty").mkdir()

    with pytest.raises(RuntimeError, match=r"'.*empty' has no index\.html"):
        main.create_app(tmp_path / "empty")


def test_without_a_folder_there_is_only_the_api(
    build_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that a build lying nearby is not served unless it is named."""
    monkeypatch.chdir(build_directory.parent)
    with testclient.TestClient(main.create_app()) as client:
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
