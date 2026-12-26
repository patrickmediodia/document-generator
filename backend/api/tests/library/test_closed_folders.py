"""Tests a start on folders that the app may not open."""

from collections.abc import Iterator
import contextlib
import os
import pathlib

import apps
from fastapi import testclient
import pytest

from app import errors

pytestmark = pytest.mark.skipif(
    os.geteuid() == 0, reason="root opens every folder"
)


@contextlib.contextmanager
def _closed(folder: pathlib.Path, mode: int) -> Iterator[None]:
    folder.chmod(mode)
    try:
        yield
    finally:
        folder.chmod(0o700)


def _start(data_directory: pathlib.Path) -> None:
    application = apps.create(data_directory)
    with testclient.TestClient(application, base_url="http://localhost"):
        pass


@pytest.mark.parametrize("name", [".", "files"])
@pytest.mark.parametrize("mode", [0o000, 0o100, 0o600])
def test_says_what_to_do(
    data_directory: pathlib.Path, name: str, mode: int
) -> None:
    """Checks the advice that the guide promises."""
    _start(data_directory)

    with (
        _closed(data_directory / name, mode),
        pytest.raises(errors.StartError) as caught,
    ):
        _start(data_directory)

    assert str(data_directory) in str(caught.value)
    assert "Check that the app can read and write it" in str(caught.value)
