"""Keeps uploader records and applies the delete rule inside a transaction."""

import uuid

import sqlalchemy as sa
from sqlalchemy import orm

from app import api_models
from app import errors
from app.library.database import tables
from app.library.database import values


def _matches(account: values.Account) -> sa.ColumnElement[bool]:
    return sa.and_(
        tables.Person.issuer == account.issuer,
        tables.Person.subject == account.subject,
    )


def rename(session: orm.Session, account: values.Account) -> None:
    """Refreshes an uploader's display name without creating a person."""
    session.execute(
        sa.update(tables.Person)
        .where(_matches(account), tables.Person.name != account.name)
        .values(name=account.name)
    )


def uploader(
    session: orm.Session, account: values.Account | None
) -> str | None:
    """Returns the uploader ID, making a row only for a new uploader."""
    if account is None:
        return None
    query = sa.select(tables.Person.id).where(_matches(account))
    existing = session.scalar(query)
    if existing is not None:
        return existing
    identifier = str(uuid.uuid4())
    session.add(
        tables.Person(
            id=identifier,
            issuer=account.issuer,
            subject=account.subject,
            name=account.name,
        )
    )
    session.flush()
    return identifier


def may_delete(account: values.Account | None) -> sa.ColumnElement[bool]:
    """Returns the permission for a template joined to its uploader."""
    if account is None or account.is_administrator:
        return sa.true()
    return sa.and_(tables.Person.id.is_not(None), _matches(account))


def require_delete(
    session: orm.Session, identifier: uuid.UUID, account: values.Account | None
) -> None:
    """Checks the same permission that the lists show.

    Raises:
        RefusedError: A template exists and this account may not delete it.
    """
    if account is None or account.is_administrator:
        return
    query = (
        sa.select(may_delete(account))
        .select_from(tables.Template)
        .outerjoin(tables.Person)
        .where(tables.Template.id == str(identifier))
    )
    if session.scalar(query) is False:
        raise errors.RefusedError(
            api_models.ErrorCode.NOT_PERMITTED,
            "Only the uploader or an administrator can delete this template.",
        )


def unused() -> sa.ColumnElement[bool]:
    """Returns the condition for a person without even a binned template."""
    owns = sa.select(tables.Template.id).where(
        tables.Template.uploaded_by == tables.Person.id
    )
    return ~owns.exists()


def forget_unused(session: orm.Session) -> None:
    """Removes each person whose last template is gone for good."""
    session.execute(
        sa.delete(tables.Person).where(unused()),
        execution_options={"synchronize_session": False},
    )
