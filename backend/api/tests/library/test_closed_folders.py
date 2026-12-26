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


def test_says_so_if_nothing_can_be_added(data_directory: pathlib.Path) -> None:
    """Checks a folder that can be read, in which SQLite makes its journal."""
    _start(data_directory)

    with (
        _closed(data_directory, 0o500),
        pytest.raises(errors.StartError) as caught,
    ):
        _start(data_directory)

    assert "Check that the app can read and write it" in str(caught.value)


def test_says_that_files_is_not_a_folder(
    data_directory: pathlib.Path,
) -> None:
    """Checks a file in its place, which stays as it is."""
    data_directory.mkdir()
    (data_directory / "files").write_bytes(b"something else")

    with pytest.raises(errors.StartError) as caught:
        _start(data_directory)

    assert str(caught.value) == (
        f'Cannot open the library in {data_directory}: "files" in it is not a'
        " folder. Nothing was changed. Move it away, and put the library's"
        " folder there or restore a saved copy."
    )
    assert (data_directory / "files").read_bytes() == b"something else"
    assert not (data_directory / "templates.sqlite3").exists()
