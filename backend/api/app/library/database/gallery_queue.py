"""Finds immutable versions for blank gallery preparation."""

import re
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


def batch(
    database: operations.Database, after: bytes
) -> tuple[bytes, list[Version]] | None:
    """Reads a page of committed uploads.

    Returns:
        The last stored key and valid versions from up to 32 rows, or None
        when there are no more rows.
    """
    query = (
        _current()
        .with_only_columns(
            sa.cast(tables.Template.id, sa.LargeBinary),
            tables.Version.number,
            sa.cast(tables.Version.sha256, sa.LargeBinary),
        )
        .where(
            tables.Template.deleted_at.is_(None),
            sa.func.typeof(tables.Template.id) == "text",
            sa.func.typeof(tables.Version.number) == "integer",
            tables.Template.id > sa.cast(sa.literal(after), sa.Text),
        )
        .order_by(tables.Template.id)
        .limit(32)
    )
    with database.reading() as session:
        rows = session.execute(query).all()
    if not rows:
        return None
    versions = []
    for raw, number, fingerprint in rows:
        try:
            key = raw.decode("ascii")
            digest = fingerprint.decode("ascii")
            identifier = uuid.UUID(key)
        except ValueError:
            continue
        if str(identifier) == key and re.fullmatch("[a-f0-9]{64}", digest):
            versions.append(Version(identifier, number, digest))
    return rows[-1][0], versions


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
