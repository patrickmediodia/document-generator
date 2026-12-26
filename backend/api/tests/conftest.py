"""Provides an application that stores templates in a temporary directory."""

from collections.abc import Iterator
import pathlib
import tempfile

import apps
import backups
import builds
from fastapi import testclient
import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    """Adds the option for a longer race."""
    parser.addoption(
        "--race-seconds",
        type=float,
        default=1.0,
        help="How long processes add and delete the same files.",
    )


@pytest.fixture(autouse=True)
def _never_the_default_directory(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOCGEN_DATA_DIR", str(tmp_path / "from-environment"))


@pytest.fixture(name="data_directory")
def _data_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    return tmp_path / "data"


@pytest.fixture(name="disk_directory")
def _disk_directory(pytestconfig: pytest.Config) -> Iterator[pathlib.Path]:
    # pytest's temporary folders may be in memory. Its cache is beside the code.
    assert pytestconfig.cache is not None
    parent = pytestconfig.cache.mkdir("disk")
    with tempfile.TemporaryDirectory(dir=parent) as directory:
        yield pathlib.Path(directory) / "data"


@pytest.fixture(name="client")
def _client(data_directory: pathlib.Path) -> Iterator[testclient.TestClient]:
    application = apps.create(data_directory)
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        yield client


@pytest.fixture(name="build_directory")
def _build_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    return builds.write(tmp_path / "dist")


@pytest.fixture(name="folders")
def _folders(
    data_directory: pathlib.Path, tmp_path: pathlib.Path
) -> backups.Folders:
    backup = tmp_path / "backup"
    backup.mkdir()
    return backups.Folders(data_directory, backup)
