"""Tests that no file is removed while the database is damaged."""

import pathlib

import bins
import damage_database
import pytest
import statements
import stores

from app import errors

_GUIDE = '"A damaged database" in docs/deployment/containers.md'
_VICTIM = b"a good file"
_BINNED = b"a file in the recycle bin"


@pytest.fixture(name="damaged")
def _damaged(data_directory: pathlib.Path) -> pathlib.Path:
    """Damages the index that says which template has the first file.

    Returns:
        The data directory, with one template in the gallery and one in the
        recycle bin.
    """
    store = stores.store(data_directory)
    store.prepare()
    store.add(stores.template(_VICTIM, "Good"), _VICTIM)
    binned = stores.template(_BINNED, "Binned")
    store.add(binned, _BINNED)
    bins.of(store).move(binned.id)
    damage_database.spoil_index(data_directory, stores.template(_VICTIM).sha256)
    return data_directory


def _files(directory: pathlib.Path) -> set[bytes]:
    return {path.read_bytes() for path in directory.glob("files/??/*")}


def test_a_start_keeps_every_file_and_says_why(
    damaged: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks that what can be read is still listed and opened."""
    store = stores.store(damaged)

    store.prepare()

    assert _files(damaged) == {_VICTIM, _BINNED}
    (summary,) = store.summaries()
    assert summary.name == "Good"
    assert "database is damaged" in caplog.text
    assert _GUIDE in caplog.text


def test_the_hourly_clean_up_keeps_every_file(
    damaged: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks the clean-up that follows the count of days."""
    bins.day_count(damaged, bins.Clock()).run()

    assert _files(damaged) == {_VICTIM, _BINNED}
    assert _GUIDE in caplog.text


def test_an_upload_to_a_full_library_keeps_every_file(
    damaged: pathlib.Path,
) -> None:
    """Checks the clean-up that looks for room."""
    store = stores.store(damaged, limit_bytes=1)

    with pytest.raises(errors.RefusedError):
        store.add(stores.template(b"new"), b"new")

    assert _files(damaged) == {_VICTIM, _BINNED}


def test_deleting_for_good_leaves_the_file(
    damaged: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks that the template is gone, and the log names what stays."""
    in_the_bin = bins.of(stores.store(damaged))
    (entry,) = in_the_bin.entries()

    in_the_bin.delete_for_good(entry.id)

    assert not in_the_bin.entries()
    assert _files(damaged) == {_VICTIM, _BINNED}
    assert stores.template(_BINNED).sha256 in caplog.text
    assert _GUIDE in caplog.text


def test_a_record_that_lost_its_partner_stops_the_clean_up(
    data_directory: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks a template without its version, which no index disagrees with."""
    store = stores.store(data_directory)
    store.prepare()
    store.add(stores.template(_VICTIM), _VICTIM)
    # This connection does not ask for the references to be kept.
    stores.query(data_directory, "DELETE FROM versions")

    store.prepare()

    assert _files(data_directory) == {_VICTIM}
    assert _GUIDE in caplog.text


def test_a_file_in_use_is_not_forgotten_whatever_the_index_says(
    damaged: pathlib.Path,
) -> None:
    """Checks the last look before a removal by itself."""
    database = stores.store(damaged).database
    sha256 = stores.template(_VICTIM).sha256

    with database.change(sha256) as change:
        assert not change.forget_file()

    with database.change(sha256) as change:
        assert change.is_announced()


def test_a_sound_database_is_not_checked_for_nothing(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that a start without anything to remove skips the long check."""
    store = stores.store(data_directory)
    store.prepare()
    store.add(stores.template(_VICTIM), _VICTIM)
    ran: list[str] = []
    statements.before_each(monkeypatch, lambda _, sql: ran.append(sql))

    store.prepare()

    assert ran
    assert "PRAGMA integrity_check" not in ran
