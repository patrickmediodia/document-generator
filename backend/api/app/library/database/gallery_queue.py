"""Finds immutable versions for blank gallery preparation."""

import typing
import uuid

import sqlalchemy as sa
from sqlalchemy import orm

from app.library.database import operations
from app.library.database import tables


class Version(typing.NamedTuple):
    """The identity of one original."""

    identifier: uuid.UUID
    number: int
    sha256: str


def _current() -> sa.Select[str, int, str]:
    return sa.select(
        tables.Template.id, tables.Version.number, tables.Version.sha256
    ).join(
        tables.Version,
        sa.and_(
            tables.Version.template_id == tables.Template.id,
            tables.Version.number == tables.Template.current_version,
        ),
    )


def batch(database: operations.Database, after: str) -> list[Version]:
    """Reads a page of committed uploads.

    Returns:
        Up to 32 active versions after the cursor.
    """
    query = (
        _current()
        .where(tables.Template.deleted_at.is_(None), tables.Template.id > after)
        .order_by(tables.Template.id)
        .limit(32)
    )
    with database.reading() as session:
        return [
            Version(uuid.UUID(key), number, digest)
            for key, number, digest in session.execute(query)
        ]


def current(session: orm.Session, identifier: uuid.UUID) -> Version | None:
    """Checks membership under the caller's library guard.

    Returns:
        The active version or None.
    """
    query = _current().where(
        tables.Template.id == str(identifier),
        tables.Template.deleted_at.is_(None),
    )
    row = session.execute(query).first()
    if row is None:
        return None
    return Version(identifier, row[1], row[2])


def exists(database: operations.Database, identifier: str) -> bool:
    """Looks for a template, including in the bin.

    Returns:
        Whether the library retains it.
    """
    query = sa.select(tables.Template.id).where(
        tables.Template.id == identifier
    )
    with database.reading() as session:
        return session.scalar(query) is not None
