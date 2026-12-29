"""Tests that no damage to the database costs a template its file.

A disk that fails changes a bit, or loses a write, so that a page keeps its
older content. Each table and index is damaged in both ways. Then the app does
everything that removes files.
"""

import contextlib
import pathlib
import typing

import bins
import damage_database
import hypothesis
from hypothesis import strategies as st
import pytest
import stores

from app import api_models
from app import errors
from app.library.database import values

_NAMES = (
    "files",
    "people",
    "sqlite_autoindex_people_1",
    "sqlite_autoindex_people_2",
    "sqlite_autoindex_templates_1",
    "sqlite_autoindex_versions_1",
    "sqlite_schema",
    "templates",
    "templates_name_key",
    "templates_updated_at",
    "templates_uploaded_by",
    "versions",
    "versions_sha256",
)
# Enough that tables and indexes have several pages.
_TEMPLATES = 60


class _Library(typing.NamedTuple):
    """A library that can be damaged and made whole again.

    Attributes:
        directory: The data directory.
        database: The whole database.
        early: The same database when it had half of the templates.
        pages: The pages of each table and index.
        files: The file of each template, by its fingerprint.
        doomed: A template in the recycle bin.
    """

    directory: pathlib.Path
    database: bytes
    early: bytes
    pages: dict[str, list[int]]
    files: dict[str, bytes]
    doomed: api_models.Template


@pytest.fixture(name="library", scope="module")
def _library(tmp_path_factory: pytest.TempPathFactory) -> _Library:
    directory = tmp_path_factory.mktemp("damaged") / "data"
    store = stores.store(directory)
    store.prepare()
    files = {}
    early = b""
    for number in range(_TEMPLATES):
        if number == _TEMPLATES // 2:
            early = (directory / "templates.sqlite3").read_bytes()
        content = f"file {number}".encode()
        doomed = stores.template(content, f"Template {number} " + "x" * 100)
        # Give each upload a new owner so the ownership pages change too.
        owner = values.Account(
            issuer="https://example.org",
            subject=str(number),
            name=f"Owner {number}",
            is_administrator=False,
        )
        store.add(doomed, content, owner)
        files[doomed.sha256] = content
    bins.of(store).move(doomed.id)
    # The clean-up has work to do: the record of an upload that was stopped.
    unused = stores.template(b"stopped").sha256
    with store.database.change(unused) as change:
        change.announce(7)
    return _Library(
        directory,
        (directory / "templates.sqlite3").read_bytes(),
        early,
        damage_database.objects(directory),
        files,
        doomed,
    )


def _make_whole(library: _Library) -> None:
    for path in library.directory.glob("templates.sqlite3*"):
        path.unlink()
    (library.directory / "templates.sqlite3").write_bytes(library.database)
    for sha256, content in library.files.items():
        path = stores.file_path(library.directory, sha256)
        if not path.exists():
            path.write_bytes(content)


def _do_all_that_removes_files(library: _Library) -> None:
    """Starts, uploads to a full library, counts a day and deletes for good."""
    store = stores.store(library.directory, limit_bytes=1)
    try:
        store.prepare()
    except errors.StartError:
        return
    refusals = (errors.StorageError, errors.RefusedError)
    with contextlib.suppress(*refusals):
        store.add(stores.template(b"new"), b"new")
    with contextlib.suppress(*refusals):
        bins.day_count(library.directory, bins.Clock()).run()
    with contextlib.suppress(*refusals):
        bins.of(store).delete_for_good(library.doomed.id)
    with contextlib.suppress(*refusals):
        bins.day_count(library.directory, bins.Clock()).run()


def _lost(library: _Library) -> set[str]:
    return {
        sha256
        for sha256, content in library.files.items()
        if sha256 != library.doomed.sha256
        and (
            not (path := stores.file_path(library.directory, sha256)).is_file()
            or path.read_bytes() != content
        )
    }


def test_damages_every_table_and_index(library: _Library) -> None:
    """Checks that a new table or index is added to the list above."""
    assert set(library.pages) == set(_NAMES)


@pytest.mark.parametrize("name", _NAMES)
def test_an_older_page_costs_no_file(library: _Library, name: str) -> None:
    """Puts back each page of a table or index as it was earlier."""
    size = len(damage_database.page(library.directory, 1))
    for number in library.pages[name]:
        earlier = library.early[(number - 1) * size : number * size]
        if not earlier:
            continue
        _make_whole(library)
        damage_database.put_page(library.directory, number, earlier)

        _do_all_that_removes_files(library)

        assert not _lost(library), f"page {number}"


@pytest.mark.parametrize("name", _NAMES)
@hypothesis.settings(max_examples=30, deadline=None, derandomize=True)
@hypothesis.given(data=st.data())
def test_a_changed_bit_costs_no_file(
    library: _Library, name: str, data: st.DataObject
) -> None:
    """Changes one bit anywhere in a table or index."""
    _make_whole(library)
    number = data.draw(st.sampled_from(library.pages[name]))
    content = damage_database.page(library.directory, number)
    bit = data.draw(st.integers(0, len(content) * 8 - 1))
    damage_database.put_page(
        library.directory, number, damage_database.flip(content, bit)
    )

    _do_all_that_removes_files(library)

    assert not _lost(library)
