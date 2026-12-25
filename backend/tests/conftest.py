"""Provides an application that stores templates in a temporary directory."""

from collections.abc import Iterator
import pathlib

import apps
import builds
from fastapi import testclient
import pytest


@pytest.fixture(autouse=True)
def _never_the_default_directory(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOCGEN_DATA_DIR", str(tmp_path / "from-environment"))


@pytest.fixture(name="data_directory")
def _data_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    return tmp_path / "data"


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
