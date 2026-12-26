"""Upgrades a library to the current format, when the app starts.

Format 3 has one table, `templates`, where each template has one file. Format 4
keeps a template's name in `templates` and its file in `versions`, where the
file of a format 3 template is version 1. It also lets no two templates in the
gallery have one name, so equal names get a number, as in "Invoice (2)".

The whole upgrade is one transaction with the rest of the start. So whatever
stops it, the library is wholly the old one or wholly the new one, and the next
start finishes the work. No Word file is read or written, and tables that the
app does not know stay. A damaged library is not upgraded.

A foreign key must not be left referring to `templates` while a step replaces
it: SQLite makes the key follow the old table as that is renamed, and it breaks
when the old table is dropped. Format 4's `versions` refers to `templates`, so a
later step that replaces `templates` must rebuild `versions` too, and any other
table that refers to it. No table that the app does not know may refer to it.

A format has steps in `_STEPS`, under the number that they start from. To add a
format, add its steps there.
"""

from collections.abc import Callable, Iterator
import itertools
import logging
import pathlib
import sqlite3

from app import errors
from app.library import template_names
from app.library.database import sqlite_connection
from app.library.database import sqlite_format
from app.library.database import sqlite_rows
from app.library.database import sqlite_soundness

_LOGGER = logging.getLogger("uvicorn.error")


def _set_old_templates_aside(connection: sqlite3.Connection) -> None:
    connection.execute("ALTER TABLE templates RENAME TO templates_format_3")


def _create_format_4(connection: sqlite3.Connection) -> None:
    sqlite_format.create(connection, 4)


def _unique_names(
    connection: sqlite3.Connection,
) -> Iterator[tuple[str, str, int]]:
    """Gives each template of format 3 a name that no other one has.

    First every name stays with the oldest template that has it. Only then do
    the others get numbers, so that no number is taken from a template whose
    name already has it.

    Yields:
        The name, its key and the row number of each template.
    """
    taken: set[str] = set()
    others: list[tuple[int, str]] = []
    oldest_first = (
        "SELECT rowid, name FROM templates_format_3 ORDER BY uploaded_at, rowid"
    )
    for row, name in connection.execute(oldest_first):
        key = template_names.name_key(name)
        if key in taken:
            others.append((row, name))
        else:
            taken.add(key)
            yield name, key, row
    # Where to go on for names that are numbered alike, so that each number is
    # tried once and not once for every template.
    next_numbers: dict[str, int] = {}
    for row, name in others:
        alike = template_names.name_key(template_names.numbered(name, 2))
        number = next(
            number
            for number in itertools.count(next_numbers.get(alike, 2))
            if template_names.name_key(template_names.numbered(name, number))
            not in taken
        )
        next_numbers[alike] = number + 1
        new_name = template_names.numbered(name, number)
        key = template_names.name_key(new_name)
        taken.add(key)
        yield new_name, key, row


def _copy_templates(connection: sqlite3.Connection) -> None:
    connection.executemany(
        "INSERT INTO templates (id, name, name_key, updated_at,"
        " current_version) SELECT id, ?, ?, uploaded_at, 1"
        " FROM templates_format_3 WHERE rowid = ?",
        _unique_names(connection),
    )


def _copy_versions(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO versions (template_id, number, uploaded_at, fields,"
        " notices, sha256) SELECT id, 1, uploaded_at, fields, notices, sha256"
        " FROM templates_format_3"
    )


def _drop_old_templates(connection: sqlite3.Connection) -> None:
    connection.execute("DROP TABLE templates_format_3")


_STEPS: dict[int, tuple[Callable[[sqlite3.Connection], None], ...]] = {
    3: (
        _set_old_templates_aside,
        _create_format_4,
        _copy_templates,
        _copy_versions,
        _drop_old_templates,
    ),
}


def _require_readable(
    connection: sqlite3.Connection, directory: pathlib.Path
) -> None:
    """Refuses to upgrade a library that would lose something on the way.

    Raises:
        StartError: A template cannot be read, or has lost its file's record.
    """
    rows = sqlite_rows.unreadable_templates(connection)
    broken = connection.execute("PRAGMA foreign_key_check(templates)")
    rows += [f"row {row} (no record of its file)" for _, row, *_ in broken]
    if rows:
        named = ", ".join(rows)
        raise errors.StartError(
            f"The library in {directory} cannot be upgraded for this version,"
            " because these templates cannot be read:"
            f" {named}. Nothing was changed. Start the version that"
            " you used before, which still opens the library, and see"
            " what docs/containers.md says when an update cannot upgrade the"
            " library."
        )


def _upgrade(connection: sqlite3.Connection, directory: pathlib.Path) -> None:
    """Runs the steps from the library's format to the current one.

    Raises:
        UnreadableDatabaseError: The library is damaged.
    """
    old = sqlite_format.read_version(connection)
    # The damage would not show in the new tables. What it hides would be
    # missing in them, and then its files would go.
    if not sqlite_soundness.is_whole(connection):
        raise errors.UnreadableDatabaseError(
            "its tables and indexes do not agree"
        )
    _require_readable(connection, directory)
    for version in range(old, sqlite_format.SCHEMA_VERSION):
        _LOGGER.info(
            "Upgrading the library from format %d to %d. This can take a"
            " while.",
            version,
            version + 1,
        )
        for step in _STEPS[version]:
            step(connection)


def start(path: pathlib.Path, directory: pathlib.Path) -> None:
    """Creates a blank library, or upgrades an older one.

    Nothing is written to a library that lacks nothing.

    Args:
        path: The database, which must exist.
        directory: The data directory, to name it.

    Raises:
        StartError: The library has a format that cannot be opened, or cannot
            be upgraded. Nothing was changed.
        DiskFullError: There is no room to write to a library that needs no
            upgrade.
        UnreadableDatabaseError: Such a library is damaged.
        StorageError: The database cannot be read or written.
    """
    older = False
    try:
        with sqlite_connection.transaction(path, "IMMEDIATE") as connection:
            sqlite_format.require_openable(connection, directory)
            if not sqlite_format.is_blank(connection):
                version = sqlite_format.read_version(connection)
                older = version < sqlite_format.SCHEMA_VERSION
            if older:
                _upgrade(connection, directory)
            # A change needs a journal, and a full disk may not take one more
            # file.
            if not sqlite_format.lacks_nothing(connection):
                sqlite_format.create(connection)
    except errors.UnreadableDatabaseError as error:
        if not older:
            raise
        raise errors.StartError(
            f"The library in {directory} cannot be upgraded for this version,"
            f" because its database is damaged: {error}. Nothing was changed."
            " Keep the library as it is, then restore a saved copy. See"
            ' "A damaged database" in docs/containers.md, also before you start'
            " the version that you used before."
        ) from error
    except errors.DiskFullError as error:
        if not older:
            raise
        raise errors.StartError(
            f"The library in {directory} must be upgraded for this version,"
            " and the disk has no room for that. Nothing was changed. Make room"
            " for three times the size of templates.sqlite3, then start again."
        ) from error
