"""Provides an application that stores templates in a temporary directory."""

from collections.abc import Iterator
import pathlib

from fastapi import testclient
import pytest

from app import main


@pytest.fixture(name="data_directory")
def _data_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    return tmp_path / "data"


@pytest.fixture(name="client")
def _client(data_directory: pathlib.Path) -> Iterator[testclient.TestClient]:
    application = main.create_app(data_directory)
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        yield client
