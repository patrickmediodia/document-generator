"""Tests checking a copy and putting it in the place of the library."""

from collections.abc import Callable
import contextlib
import pathlib
import shutil
import uuid

import backups
import bins
import pytest
import stores

from app import errors
from app.library import file_folder
from app.library import library_use
from app.library.database import values

_FIRST = b"first"
_SECOND = b"second"
_LATER = b"later"


def _everything(directory: pathlib.Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def _saved(folders: backups.Folders) -> str:
    backups.add(folders.data, _FIRST, _SECOND)
    return folders.save()


def _copy_path(folders: backups.Folders, name: str) -> pathlib.Path:
    return folders.backup / "copies" / f"{name}.sqlite3"


def _newer(path: pathlib.Path) -> None:
    stores.query(path.parent, "PRAGMA user_version = 99", name=path.name)


def _version(number: int) -> Callable[[pathlib.Path], None]:
    def older(path: pathlib.Path) -> None:
        stores.query(
            path.parent, f"PRAGMA user_version = {number}", name=path.name
        )

    return older


def _cut(path: pathlib.Path) -> None:
    path.write_bytes(path.read_bytes()[: path.stat().st_size // 2])


def _text(path: pathlib.Path) -> None:
    path.write_text("not a database, only some words\n" * 100)


def _empty(path: pathlib.Path) -> None:
    path.write_bytes(b"")


def _with_a_trigger(path: pathlib.Path) -> None:
    stores.query(
        path.parent,
        "CREATE TRIGGER t AFTER INSERT ON templates BEGIN"
        " DELETE FROM templates; END",
        name=path.name,
    )


def _missing_file(path: pathlib.Path) -> None:
    sha256 = stores.template(_FIRST).sha256
    stores.file_path(path.parents[1], sha256).unlink()


def _changed_file(path: pathlib.Path) -> None:
    sha256 = stores.template(_FIRST).sha256
    stores.file_path(path.parents[1], sha256).write_bytes(b"FIRST")


@pytest.mark.parametrize(
    ("spoil", "reason"),
    [
        (_newer, "newer version"),
        (_version(3), "made before version 0.1.0"),
        (_version(2), "not a library of this version"),
        (_version(1), "not a library of this version"),
        (_cut, "damaged"),
        (_text, "damaged"),
        (_empty, "not a library"),
        (_with_a_trigger, "not a library"),
        (_missing_file, stores.template(_FIRST).sha256),
        (_changed_file, stores.template(_FIRST).sha256),
    ],
)
def test_a_damaged_or_newer_copy_is_refused(
    folders: backups.Folders,
    spoil: Callable[[pathlib.Path], None],
    reason: str,
) -> None:
    """Checks that both commands say why, and the library stays as it was."""
    name = _saved(folders)
    assert folders.run("check").code == 0
    spoil(_copy_path(folders, name))
    before = _everything(folders.data)

    checked = folders.run("check")
    restored = folders.run("restore", name)

    assert (checked.code, restored.code) == (1, 1)
    assert reason in checked.output
    assert reason in restored.output
    assert _everything(folders.data) == before


def test_check_names_a_damaged_file_of_the_library(
    folders: backups.Folders,
) -> None:
    """Checks the library itself."""
    _saved(folders)
    assert folders.run("check", "library").code == 0
    sha256 = stores.template(_SECOND).sha256
    stores.file_path(folders.data, sha256).unlink()

    ran = folders.run("check", "library")

    assert ran.code == 1
    assert sha256 in ran.output


def test_restores_over_a_newer_library(folders: backups.Folders) -> None:
    """Brings back deleted templates, and removes what came later."""
    name = _saved(folders)
    backups.delete_all(folders.data)
    backups.add(folders.data, _LATER)
    stores.query(folders.data, "PRAGMA user_version = 99")

    ran = folders.run("restore", name)

    assert ran.code == 0, ran.output
    assert backups.contents(folders.data) == {_FIRST, _SECOND}
    assert not stores.leftovers(folders.data)
    database = folders.data / "templates.sqlite3"
    assert database.stat().st_mode & 0o777 == 0o600


def test_restores_into_an_empty_folder(folders: backups.Folders) -> None:
    """Checks a new computer."""
    name = _saved(folders)
    shutil.rmtree(folders.data)

    assert folders.run("restore", name).code == 0

    assert backups.contents(folders.data) == {_FIRST, _SECOND}


def _garbage(directory: pathlib.Path) -> None:
    (directory / "templates.sqlite3").write_bytes(b"garbage" * 1000)
    (directory / "templates.sqlite3-journal").write_bytes(b"garbage")


def test_restores_over_a_damaged_library(folders: backups.Folders) -> None:
    """Checks a database and a file that cannot be read."""
    name = _saved(folders)
    _garbage(folders.data)
    sha256 = stores.template(_FIRST).sha256
    stores.file_path(folders.data, sha256).write_bytes(b"damaged")

    ran = folders.run("restore", name)

    assert ran.code == 0, ran.output
    assert backups.contents(folders.data) == {_FIRST, _SECOND}
    assert not (folders.data / "templates.sqlite3-journal").exists()


def test_refuses_to_restore_while_the_app_runs(
    folders: backups.Folders,
) -> None:
    """Checks the lock that a running app holds."""
    name = _saved(folders)
    backups.delete_all(folders.data)

    with stores.client(folders.data):
        ran = folders.run("restore", name)
        assert folders.run("save").code == 0

    assert ran.code == 1
    assert "stop app" in ran.output
    assert backups.contents(folders.data) == set()
    assert folders.run("restore", name).code == 0


def test_an_app_does_not_start_during_a_restore(
    folders: backups.Folders,
) -> None:
    """Checks the other side of the lock."""
    _saved(folders)

    with (
        library_use.alone(folders.data),
        pytest.raises(errors.LockedError, match="being restored"),
        stores.client(folders.data),
    ):
        pass


@pytest.mark.parametrize("name", ["20000101-000000", "../../etc/passwd"])
def test_refuses_a_name_without_a_copy(
    folders: backups.Folders, name: str
) -> None:
    """Checks that the answer lists the copies that there are."""
    saved = _saved(folders)

    ran = folders.run("restore", name)

    assert ran.code == 1
    assert saved in ran.output


def test_says_that_there_is_no_copy_yet(folders: backups.Folders) -> None:
    """Checks an empty backup folder."""
    ran = folders.run("check")

    assert ran.code == 1
    assert "no copy yet" in ran.output


def _owned_template(folders: backups.Folders) -> uuid.UUID:
    store = stores.store(folders.data)
    store.prepare()
    template = stores.template(_FIRST)
    owner = values.Account(
        "private issuer", "private subject", "private name", False
    )
    store.add(template, _FIRST, owner)
    return template.id


@pytest.mark.parametrize(
    "spoil",
    [
        "UPDATE people SET name = name || CAST(x'ff' AS TEXT)",
        "UPDATE versions SET fields = 'private words' WHERE rowid = 1",
        "UPDATE templates SET name = CAST(x'ff' AS TEXT) WHERE rowid = 1",
        "UPDATE versions SET uploaded_at = 'private words' WHERE rowid = 1",
    ],
)
def test_a_row_that_cannot_be_read_is_named(
    folders: backups.Folders, spoil: str
) -> None:
    """Checks the library and a copy of it, and that no copy is made."""
    identifier = _owned_template(folders)
    _assert_refused(folders, spoil, f"row 1 (id '{identifier}')")


def test_uploader_without_a_template_is_refused(
    folders: backups.Folders,
) -> None:
    """Rejects a person left behind when a template loses its uploader."""
    _owned_template(folders)
    _assert_refused(
        folders, "UPDATE templates SET uploaded_by = NULL", "without a template"
    )


def _assert_refused(folders: backups.Folders, spoil: str, reason: str) -> None:
    name = folders.save()
    copy = _copy_path(folders, name)
    stores.query(copy.parent, spoil, name=copy.name)
    before = _everything(folders.data)
    checked = folders.run("check", name)
    restored = folders.run("restore", name)
    assert _everything(folders.data) == before

    stores.query(folders.data, spoil)
    for ran in (
        checked,
        restored,
        folders.run("check", "library"),
        folders.run("save"),
    ):
        assert ran.code == 1
        assert reason in ran.output
        assert "private" not in ran.output
    assert folders.copies() == [name]


def test_uploader_with_only_a_binned_template(folders: backups.Folders) -> None:
    """Keeps the uploader until the last template is deleted for good."""
    identifier = _owned_template(folders)
    recycle_bin = bins.of(stores.store(folders.data))
    recycle_bin.move(identifier)
    name = folders.save()
    assert folders.run("check", name).code == 0
    recycle_bin.delete_for_good(identifier)

    assert folders.run("restore", name).code == 0
    assert recycle_bin.entries()[0].uploaded_by == "private name"


def test_saves_again_once_the_unreadable_template_is_deleted(
    folders: backups.Folders,
) -> None:
    """Checks the way out that the message gives."""
    _saved(folders)
    stores.query(
        folders.data, "UPDATE versions SET fields = '?' WHERE rowid = 1"
    )
    identifier = stores.query(
        folders.data, "SELECT id FROM templates WHERE rowid = 1"
    )[0][0]

    with stores.client(folders.data) as client:
        assert client.delete(f"/api/templates/{identifier}").status_code == 204
        removed = client.delete(f"/api/recycle-bin/{identifier}")
        assert removed.status_code == 204

    assert folders.run("save").code == 0


def test_says_how_many_templates_were_replaced(
    folders: backups.Folders,
) -> None:
    """Checks a library that is larger than the copy, and a new computer."""
    name = _saved(folders)
    backups.add(folders.data, _LATER)

    assert "It replaced 3 templates." in folders.run("restore", name).output
    shutil.rmtree(folders.data)
    assert "It replaced 0 templates." in folders.run("restore", name).output
    (folders.data / "templates.sqlite3").write_bytes(b"garbage" * 1000)
    assert "could not be read" in folders.run("restore", name).output


def test_checks_the_very_database_that_it_puts_in_place(
    folders: backups.Folders,
) -> None:
    """Restores a copy whose log, which is not restored, hides a trigger."""
    name = _saved(folders)
    copy = _copy_path(folders, name)
    prepared = folders.data.parent / "prepared.sqlite3"
    shutil.copy(copy, prepared)
    with contextlib.closing(
        stores.open_database(prepared.parent, prepared.name)
    ) as database:
        database.execute("PRAGMA journal_mode = WAL")
        database.execute(
            "CREATE TRIGGER planted AFTER INSERT ON templates BEGIN"
            " DELETE FROM templates; END"
        )
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        database.execute("DROP TRIGGER planted")
        shutil.copy(prepared, copy)
        shutil.copy(f"{prepared}-wal", f"{copy}-wal")

    ran = folders.run("restore", name)

    assert ran.code == 1, ran.output
    found = stores.query(
        folders.data, "SELECT name FROM sqlite_master WHERE type = 'trigger'"
    )
    assert not found


def test_says_that_the_copy_is_in_place_when_clearing_up_fails(
    folders: backups.Folders,
) -> None:
    """Puts a folder where only old files are expected."""
    name = _saved(folders)
    (folders.data / "files" / "00" / "stray").mkdir()

    ran = folders.run("restore", name)

    assert ran.code == 0, ran.output
    assert f"Restored copy {name}" in ran.output
    assert "could not be removed" in ran.output


def test_a_restored_recycle_bin_goes_on_counting(
    folders: backups.Folders,
) -> None:
    """Saves a library with a deleted template, and restores it."""
    backups.add(folders.data, _FIRST, _SECOND)
    store = stores.store(folders.data)
    clock = bins.Clock()
    deleted = store.summaries()[0].id
    bins.of(store, clock).move(deleted)
    count = bins.day_count(folders.data, clock)
    for _ in range(3):
        clock.pass_days(1)
        count.run()
    name = folders.save()
    assert folders.run("check", name).code == 0
    bins.of(store).delete_for_good(deleted)

    ran = folders.run("restore", name)

    assert ran.code == 0, ran.output
    entries = bins.of(store).entries()
    assert [(entry.id, entry.days_left) for entry in entries] == [(deleted, 27)]
    assert not stores.templates_without_their_file(folders.data)
    clock.pass_days(1)
    count.run()
    assert bins.of(store).entries()[0].days_left == 26


def test_check_without_a_name_checks_the_newest_copy(
    folders: backups.Folders,
) -> None:
    """Checks which of two copies it takes."""
    _saved(folders)
    backups.add(folders.data, _LATER)
    newest = folders.save()
    sha256 = stores.template(_LATER).sha256
    stores.file_path(folders.backup, sha256).unlink()

    ran = folders.run("check")

    assert ran.code == 1, ran.output
    assert newest in ran.output


def test_check_passes_a_file_that_is_deleted_while_it_reads(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that a deletion is not reported as damage."""
    backups.add(folders.data, _FIRST)
    read = file_folder.FileFolder.read
    deleted: list[str] = []

    def deleting(
        folder: file_folder.FileFolder, sha256: str, size: int
    ) -> bytes | None:
        if not deleted:
            deleted.append(sha256)
            backups.delete_all(folders.data)
        return read(folder, sha256, size)

    monkeypatch.setattr(file_folder.FileFolder, "read", deleting)

    ran = folders.run("check", "library")

    assert deleted
    assert ran.code == 0, ran.output


def test_restoring_flushes_the_folders_of_files_that_were_there(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks files whose flush may have failed before."""
    name = _saved(folders)
    flushed: set[str] = set()
    real = file_folder.FileFolder.flush_folder

    def recording(stored: file_folder.FileFolder, sha256: str) -> None:
        if stored.directory == folders.data:
            flushed.add(sha256[:2])
        real(stored, sha256)

    monkeypatch.setattr(file_folder.FileFolder, "flush_folder", recording)

    assert folders.run("restore", name).code == 0

    assert flushed >= {
        stores.template(content).sha256[:2] for content in (_FIRST, _SECOND)
    }
