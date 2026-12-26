"""Tests the upgrade of a library to the current format, also when it fails."""

from collections.abc import Callable
import os
import pathlib
import signal
import subprocess
import sys
import unicodedata

import backups
import bins
import format_3
import pytest
import statements
import stores

from app import errors
from app.library import template_names


def _start(directory: pathlib.Path) -> None:
    stores.store(directory).prepare()


def _names(directory: pathlib.Path) -> dict[str, str]:
    """Reads the name of each template of a library of either format.

    Returns:
        The names by ID.
    """
    rows = stores.query(directory, "SELECT id, name FROM templates")
    return {str(identifier): str(name) for identifier, name in rows}


def _format(directory: pathlib.Path) -> object:
    return stores.query(directory, "PRAGMA user_version")[0][0]


def _upgraded_names(directory: pathlib.Path, *names: str) -> list[str]:
    old = format_3.write(directory, *names)
    _start(directory)
    new = _names(directory)
    return [new[template.identifier] for template in old]


def _everything(directory: pathlib.Path) -> tuple[object, ...]:
    return (
        _format(directory),
        stores.query(directory, "SELECT * FROM sqlite_master ORDER BY name"),
        stores.query(directory, "SELECT * FROM templates ORDER BY id"),
        stores.query(directory, "SELECT * FROM files ORDER BY sha256"),
    )


def test_keeps_every_template(data_directory: pathlib.Path) -> None:
    """Checks each detail and file, and that the library is a sound one."""
    old = format_3.write(data_directory, "Letter", "Invoice", "Contract")

    _start(data_directory)

    assert _format(data_directory) == 4
    store = stores.store(data_directory)
    listed = store.summaries()
    assert [each.name for each in listed] == ["Contract", "Invoice", "Letter"]
    for template, summary in zip(reversed(old), listed, strict=True):
        assert str(summary.id) == template.identifier
        assert summary.uploaded_at.isoformat(timespec="microseconds") == (
            template.uploaded_at
        )
        assert store.content(summary.id) == template.content
    assert stores.query(
        data_directory,
        "SELECT number, count(*) FROM versions GROUP BY number",
    ) == [(1, 3)]
    assert not stores.leftovers(data_directory)
    assert not stores.query(
        data_directory,
        "SELECT name FROM sqlite_master WHERE name LIKE '%format%'",
    )


def test_the_upgraded_library_can_be_saved_and_checked(
    folders: backups.Folders,
) -> None:
    """Checks that its tables are the ones that a new library has."""
    format_3.write(folders.data, "Invoice", "Invoice")
    _start(folders.data)

    name = folders.save()

    assert folders.run("check", name).code == 0
    assert folders.run("check", "library").code == 0


def test_numbers_equal_names(data_directory: pathlib.Path) -> None:
    """Checks capitals, spaces and two ways of writing an accent."""
    decomposed = unicodedata.normalize("NFD", "résumé")

    assert _upgraded_names(
        data_directory,
        "Résumé",
        "RÉSUMÉ",
        "  résumé ",
        decomposed,
        "Résumé\N{NO-BREAK SPACE}",
        "Resume",
    ) == [
        "Résumé",
        "RÉSUMÉ (2)",
        "  résumé (3)",
        f"{decomposed} (4)",
        "Résumé (5)",
        "Resume",
    ]


def test_a_name_used_once_is_kept(data_directory: pathlib.Path) -> None:
    """Checks that a number is not taken from a template that has it."""
    assert _upgraded_names(
        data_directory, "Invoice", "Invoice", "Invoice (2)"
    ) == ["Invoice", "Invoice (3)", "Invoice (2)"]


def test_numbers_a_name_that_ends_in_a_number(
    data_directory: pathlib.Path,
) -> None:
    """Checks that the number that a name has stays part of it."""
    assert _upgraded_names(
        data_directory, "Report (2)", "Report (2)", "Report (2) (2)"
    ) == ["Report (2)", "Report (2) (3)", "Report (2) (2)"]


def test_a_numbered_name_is_no_longer_than_a_name_can_be(
    data_directory: pathlib.Path,
) -> None:
    """Checks two long names that are shortened to the same one."""
    longest = template_names.MAX_LENGTH
    first = "a" * (longest - 1) + "b"
    second = "a" * (longest - 1) + "c"

    new = _upgraded_names(data_directory, first, first, second, second)

    start = "a" * (longest - 4)
    assert new == [first, f"{start} (2)", second, f"{start} (3)"]


def test_the_work_grows_with_the_templates_of_one_name(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Counts the names that are tried for 2,000 templates of one name."""
    calls: list[None] = []
    real = template_names.numbered

    def counted(name: str, number: int) -> str:
        calls.append(None)
        return real(name, number)

    monkeypatch.setattr(template_names, "numbered", counted)

    new = _upgraded_names(data_directory, *["Invoice"] * 2000)

    assert new[-1] == "Invoice (2000)"
    assert len(set(new)) == 2000
    assert len(calls) < 5 * 2000


@pytest.mark.parametrize(
    "spoil",
    [
        "UPDATE templates SET fields = 'private words' WHERE rowid = 2",
        "UPDATE templates SET name = CAST(x'ff' AS TEXT) WHERE rowid = 2",
        "UPDATE templates SET uploaded_at = 'private words' WHERE rowid = 2",
        "UPDATE templates SET id = 'no id' WHERE rowid = 2",
        (
            "DELETE FROM files WHERE sha256 ="
            " (SELECT sha256 FROM templates WHERE rowid = 2)"
        ),
    ],
)
def test_a_row_that_cannot_be_read_stops_the_upgrade(
    data_directory: pathlib.Path, spoil: str
) -> None:
    """Checks that the row is named, and nothing is changed."""
    format_3.write(data_directory, "Invoice", "Invoice", "Letter")
    stores.query(data_directory, spoil)
    database = data_directory / "templates.sqlite3"
    before = database.read_bytes()

    with pytest.raises(errors.StartError) as failure:
        _start(data_directory)

    message = str(failure.value)
    assert "row 2 " in message
    assert "Nothing was changed." in message
    assert "private words" not in message
    assert database.read_bytes() == before


def test_leaves_other_tables_alone(data_directory: pathlib.Path) -> None:
    """Checks a table that another part of the app may add."""
    format_3.write(data_directory, "Invoice")
    stores.query(data_directory, "CREATE TABLE checks (words TEXT)")
    stores.query(data_directory, "INSERT INTO checks VALUES ('kept')")

    _start(data_directory)

    assert _format(data_directory) == 4
    assert stores.query(data_directory, "SELECT words FROM checks") == [
        ("kept",)
    ]


def _killed(directory: pathlib.Path, step: str) -> int:
    return subprocess.run(
        [
            sys.executable,
            "tests/helpers/library/killed.py",
            str(directory),
            "upgrade",
            step,
        ],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        cwd=pathlib.Path(__file__).resolve().parents[3],
        check=False,
        capture_output=True,
    ).returncode


def _require_whole(
    directory: pathlib.Path, old: list[format_3.Old], before: object
) -> None:
    """Requires the old library or the new one, and that a start finishes."""
    # Reading it lets SQLite undo what was not saved.
    if _format(directory) == 3:
        assert _everything(directory) == before
    _start(directory)
    assert _format(directory) == 4
    assert set(_names(directory)) == {each.identifier for each in old}
    assert not stores.templates_without_their_file(directory)
    assert not stores.leftovers(directory)


@pytest.mark.parametrize("journal", ["", "spilled "])
def test_a_kill_before_any_statement_leaves_a_whole_library(
    tmp_path: pathlib.Path, journal: str
) -> None:
    """Kills a start before each statement, until one start is not killed."""
    step = 0
    while True:
        step += 1
        directory = tmp_path / str(step)
        # Enough names that SQLite has pages to write before the end.
        old = format_3.write(directory, *["Invoice " + "x" * 200] * 40)
        before = _everything(directory)
        code = _killed(directory, f"{journal}{step}")
        _require_whole(directory, old, before)
        if code == 0:
            break
        assert code == -signal.SIGKILL
    assert step > 10


def test_a_kill_while_naming_leaves_a_journal_that_is_undone(
    data_directory: pathlib.Path,
) -> None:
    """Kills a start in the middle of one statement."""
    old = format_3.write(data_directory, *["Invoice " + "x" * 200] * 40)
    before = _everything(data_directory)

    code = _killed(data_directory, "spilled while naming")

    assert code == -signal.SIGKILL
    assert (data_directory / "templates.sqlite3-journal").stat().st_size
    _require_whole(data_directory, old, before)


def test_no_room_changes_nothing(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lets the database grow by one page more each time, until it upgrades."""
    old = format_3.write(data_directory, *["Invoice " + "x" * 200] * 200)
    before = _everything(data_directory)
    pages = stores.query(data_directory, "PRAGMA page_count")[0][0]
    assert isinstance(pages, int)
    refused = 0
    while True:
        with monkeypatch.context() as patch:
            stores.limit_pages(patch, pages + refused)
            try:
                _start(data_directory)
                break
            except errors.StartError as error:
                assert "Make room" in str(error)
                assert "Nothing was changed." in str(error)
        assert _everything(data_directory) == before
        refused += 1

    assert refused > 10
    assert set(_names(data_directory)) == {each.identifier for each in old}


def _refusing_at(step: int) -> Callable[[object, str], None]:
    count: list[None] = []

    def before(connection: object, sql: str) -> None:
        del connection, sql
        count.append(None)
        if len(count) == step:
            raise stores.disk_failure()

    return before


def test_a_failing_statement_changes_nothing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fails each statement of a start in turn, the saving one included."""
    step = 0
    while True:
        step += 1
        directory = tmp_path / str(step)
        old = format_3.write(directory, "Invoice", "Invoice")
        before = _everything(directory)
        with monkeypatch.context() as patch:
            statements.before_each(patch, _refusing_at(step))
            try:
                _start(directory)
            except errors.StartError:
                _require_whole(directory, old, before)
                continue
        _require_whole(directory, old, before)
        break
    assert step > 10


_START = """
import pathlib, sys
import stores

sys.stdin.read()
stores.store(pathlib.Path(sys.argv[1])).prepare()
"""


def test_four_starts_at_once_upgrade_once(
    disk_directory: pathlib.Path,
) -> None:
    """Checks that each start succeeds, and the names are numbered once."""
    old = format_3.write(disk_directory, *["Invoice"] * 500)
    starts = [
        subprocess.Popen(
            [sys.executable, "-c", _START, str(disk_directory)],
            env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
            cwd=pathlib.Path(__file__).resolve().parents[3],
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for _ in range(4)
    ]
    for start in starts:
        assert start.stdin is not None
        start.stdin.close()

    for start in starts:
        assert start.stderr is not None
        assert start.wait(60) == 0, start.stderr.read().decode()
        start.stderr.close()

    names = _names(disk_directory)
    assert set(names) == {each.identifier for each in old}
    assert sorted(names.values()) == sorted(
        ["Invoice", *(f"Invoice ({number})" for number in range(2, 501))]
    )


def test_a_copy_of_format_3_is_restored_and_then_upgraded(
    folders: backups.Folders,
) -> None:
    """Checks save, check and restore of a library that no start upgraded."""
    old = format_3.write(folders.data, "Invoice", "Invoice")
    before = _everything(folders.data)

    name = folders.save()
    checked = folders.run("check", name)
    library = folders.run("check", "library")

    assert (checked.code, library.code) == (0, 0), checked.output
    assert _everything(folders.data) == before
    _start(folders.data)
    assert folders.run("restore", name).code == 0
    assert _everything(folders.data) == before
    _start(folders.data)
    assert set(_names(folders.data)) == {each.identifier for each in old}
    assert _format(folders.data) == 4


def test_a_deleted_template_leaves_nothing_behind_after_the_upgrade(
    data_directory: pathlib.Path,
) -> None:
    """Checks that the old table's copy of the details was overwritten."""
    format_3.write(data_directory, "Marker4711")
    _start(data_directory)
    store = stores.store(data_directory)

    bins.remove(store, store.summaries()[0].id)

    database = (data_directory / "templates.sqlite3").read_bytes()
    assert b"Marker4711" not in database
    assert b"marker4711" not in database
