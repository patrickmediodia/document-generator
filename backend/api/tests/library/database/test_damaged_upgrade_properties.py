"""Tests that no damage to a library in format 3 costs a template its file.

The upgrade makes a new database from what it can read, and the damage would not
show in that one. So a damaged library must not be upgraded.
"""

import itertools
import pathlib
import typing

import damage_database
import format_3
import hypothesis
from hypothesis import strategies as st
import pytest
import stores

from app import errors

_NAMES = (
    "files",
    "sqlite_autoindex_templates_1",
    "sqlite_schema",
    "templates",
    "templates_sha256",
    "templates_uploaded_at",
)


class _Library(typing.NamedTuple):
    """A library that can be damaged and made whole again.

    Attributes:
        directory: The data directory.
        database: The whole database.
        early: The same database when it had fewer templates.
        pages: The pages of each table and index.
        templates: What it holds.
    """

    directory: pathlib.Path
    database: bytes
    early: bytes
    pages: dict[str, list[int]]
    templates: list[format_3.Old]


@pytest.fixture(name="library", scope="module")
def _library(tmp_path_factory: pytest.TempPathFactory) -> _Library:
    folder = tmp_path_factory.mktemp("damaged")
    names = [f"Template {number} " + "x" * 100 for number in range(60)]
    format_3.write(folder / "early", *names[:57])
    templates = format_3.write(folder / "data", *names)
    return _Library(
        folder / "data",
        (folder / "data" / "templates.sqlite3").read_bytes(),
        (folder / "early" / "templates.sqlite3").read_bytes(),
        damage_database.objects(folder / "data"),
        templates,
    )


def _make_whole(library: _Library) -> None:
    for path in library.directory.glob("templates.sqlite3*"):
        path.unlink()
    (library.directory / "templates.sqlite3").write_bytes(library.database)
    for template in library.templates:
        sha256 = stores.template(template.content).sha256
        path = stores.file_path(library.directory, sha256)
        if not path.exists():
            path.write_bytes(template.content)


def _start(library: _Library) -> str:
    """Starts the library, which must keep every file.

    Returns:
        Why it was refused, or nothing.
    """
    refused = ""
    try:
        stores.store(library.directory).prepare()
    except errors.StartError as error:
        refused = str(error)
    files = {path.read_bytes() for path in library.directory.glob("files/??/*")}
    assert files == {template.content for template in library.templates}
    return refused


def test_damages_every_table_and_index(library: _Library) -> None:
    """Checks that the list above is whole."""
    assert set(library.pages) == set(_NAMES)


@pytest.mark.parametrize("together", [1, 2])
def test_older_pages_cost_no_file(library: _Library, together: int) -> None:
    """Puts back pages as they were, alone and two at a time."""
    size = len(damage_database.page(library.directory, 1))
    where = {
        number: name
        for name, numbers in library.pages.items()
        for number in numbers
    }
    older = {
        number: earlier
        for number in where
        if (earlier := library.early[(number - 1) * size : number * size])
        and earlier != library.database[(number - 1) * size : number * size]
    }
    assert {"templates", "templates_uploaded_at"} <= {
        where[number] for number in older
    }
    for numbers in itertools.combinations(older, together):
        _make_whole(library)
        for number in numbers:
            damage_database.put_page(library.directory, number, older[number])

        _start(library)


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

    _start(library)


def test_says_what_to_do_and_changes_nothing(library: _Library) -> None:
    """Checks an index that lost what the table has."""
    _make_whole(library)
    size = len(damage_database.page(library.directory, 1))
    (number,) = library.pages["templates_uploaded_at"][-1:]
    earlier = library.early[(number - 1) * size : number * size]
    damage_database.put_page(library.directory, number, earlier)
    database = library.directory / "templates.sqlite3"
    before = database.read_bytes()

    refused = _start(library)

    assert "its database is damaged" in refused
    assert "Nothing was changed." in refused
    assert '"A damaged database" in docs/containers.md' in refused
    assert database.read_bytes() == before
