"""Checks a database, and settles one that is to be replaced."""

import pathlib
import typing

import sqlalchemy as sa
from sqlalchemy import orm

from app import errors
from app.library.database import operations
from app.library.database import people
from app.library.database import rows
from app.library.database import tables
from app.library.database import values
from app.library.database.sqlite import connection
from app.library.database.sqlite import soundness
from app.library.database.sqlite import table_format


class Listing(typing.NamedTuple):
    """What a sound database holds.

    Attributes:
        templates: How many templates it has.
        files: The files that they use.
    """

    templates: int
    files: list[values.StoredFile]


def _problem(session: orm.Session) -> str:
    """Looks for what keeps a database from being a sound library.

    Returns:
        What is wrong, or nothing.
    """
    raw = connection.raw(session)
    version = table_format.read_version(raw)
    if version not in table_format.SUPPORTED:
        return table_format.unopened_reason(version)
    if not table_format.has_only_its_tables(raw):
        return "it is not a library that the app made"
    if not soundness.is_sound(raw):
        return "its database is damaged"
    if version == table_format.SCHEMA_VERSION:
        unused = sa.select(tables.Person.id).where(people.unused())
        if session.scalar(sa.select(unused.exists())):
            return "it holds an uploader without a template"
    return ""


def _decoded(value: object) -> str:
    if not isinstance(value, bytes):
        raise TypeError("a text did not arrive as bytes")
    return value.decode()


def _unreadable_templates(session: orm.Session) -> list[str]:
    """Names each row that does not read back as a whole template.

    Returns:
        The number and ID of each such row. Nothing else that a row holds, as
        it is private.
    """
    # Text arrives as bytes, so that one that is not UTF-8 fails its own row
    # and not the whole query.
    raw = connection.raw(session)
    has_people = table_format.read_version(raw) == table_format.SCHEMA_VERSION
    raw.text_factory = bytes
    number: sa.ColumnClause[int] = sa.literal_column("templates.rowid")
    every_version = sa.select(
        number,
        tables.Template.id,
        tables.Template.name,
        tables.Version.uploaded_at,
        tables.Version.sha256,
        tables.Version.fields,
        tables.Version.notices,
        tables.Person.name if has_people else sa.null(),
    ).join(tables.Version, tables.Version.template_id == tables.Template.id)
    if has_people:
        every_version = every_version.outerjoin(tables.Person)
    unreadable = []
    # One row at a time: the details of all of them may not fit in the backup
    # command's memory.
    one_at_a_time = every_version.execution_options(yield_per=1)
    for row, identifier, *values_of_row, uploader in session.execute(
        one_at_a_time
    ):
        try:
            found = (identifier, *values_of_row)
            rows.from_details(
                [_decoded(each) for each in found],
                allowed=True,
                uploader=None if uploader is None else _decoded(uploader),
            )
        except RecursionError, TypeError, ValueError:
            shown = operations.shown_id(identifier)
            unreadable.append(f"row {row} (id {shown!r:.38})")
    raw.text_factory = str
    return unreadable


def read(path: pathlib.Path, *, writable: bool = False) -> Listing:
    """Checks a database and reads what it holds.

    Args:
        path: The database.
        writable: True for the library itself, where SQLite may first have to
            undo an interrupted change.

    Returns:
        What it holds.

    Raises:
        BackupError: It is damaged, not a library of this version, or holds a
            template that cannot be read.
        StartError: It is the library itself, and of a format that a start
            refuses. The message says what to do.
    """
    try:
        with connection.transaction(path, writable=writable) as session:
            if writable:
                # The advice for a copy would have the owner restore over the
                # library.
                table_format.require_openable(
                    connection.raw(session), path.parent
                )
            problem = _problem(session)
            if problem:
                raise errors.BackupError(problem)
            # Details that the app could not show.
            unreadable = _unreadable_templates(session)
            if unreadable:
                named = ", ".join(unreadable)
                raise errors.BackupError(
                    "these templates cannot be read, perhaps because a newer"
                    f" version of the app made them: {named}"
                )
            return Listing(
                operations.count_templates(session),
                operations.used_files(session),
            )
    except errors.UnreadableDatabaseError as error:
        raise errors.BackupError(f"its database is damaged: {error}") from error
    except errors.StartError:
        raise
    except errors.StorageError as error:
        raise errors.BackupError(
            f"its database cannot be read: {error}"
        ) from error


def _count(path: pathlib.Path) -> int | None:
    try:
        with connection.transaction(path) as session:
            return operations.count_templates(session)
    except errors.StorageError:
        return None


def _beside(path: pathlib.Path, suffix: str) -> pathlib.Path | None:
    """Looks for a journal or log beside a database that holds something.

    Returns:
        Its path, or None if there is none.
    """
    found = path.with_name(f"{path.name}{suffix}")
    return found if found.exists() and found.stat().st_size else None


def settle(path: pathlib.Path) -> int | None:
    """Leaves a database that is to be replaced without a journal.

    A journal that stayed would be applied to the database that takes its
    place. Until SQLite has applied it, it is the only way back to a whole
    library, so it is removed only then, or if the file is no database at all.
    Without a journal the old database holds nothing to protect, whatever is
    wrong with it.

    Returns:
        How many templates it has, or None if that cannot be read.

    Raises:
        JournalError: A journal holds a change that cannot be applied now. It
            stays.
        OSError: A journal cannot be removed.
    """
    templates: int | None = 0
    if path.exists():
        try:
            with connection.transaction(path) as session:
                # Reading makes SQLite undo an interrupted change.
                query = "SELECT count(*) FROM sqlite_master"
                connection.raw(session).execute(query)
        except errors.StorageError as error:
            journal = _beside(path, "-journal") or _beside(path, "-wal")
            damaged = isinstance(error, errors.UnreadableDatabaseError)
            if journal and not damaged:
                raise errors.JournalError(journal.name, str(error)) from error
            templates = None
        else:
            templates = _count(path)
            # SQLite keeps a write-ahead log that it could not apply.
            if log := _beside(path, "-wal"):
                raise errors.JournalError(log.name, "it stayed")
    for suffix in ("-journal", "-wal", "-shm"):
        path.with_name(f"{path.name}{suffix}").unlink(missing_ok=True)
    return templates
