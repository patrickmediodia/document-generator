"""The operations on the templates of the recycle bin.

A template is in the recycle bin while `deleted_at`, `bin_days` and
`bin_day_counted` are filled. Its file stays where it is.
"""

from collections.abc import Callable
import datetime
import logging
import typing
import uuid

import sqlalchemy as sa
from sqlalchemy import orm

from app import api_models
from app.library import template_names
from app.library.database import operations
from app.library.database import people
from app.library.database import rows
from app.library.database import tables
from app.library.database import values

_LOGGER = logging.getLogger("uvicorn.error")
# No object of a row is kept in a session, so none has to be brought up to date.
_NO_SYNC = {"synchronize_session": False}


def _entries(
    number: sa.ColumnElement[int | None],
    account: values.Account | None,
) -> sa.Select[int | None, str, str, str, int, int, str, bool, str | None]:
    held = orm.aliased(tables.Version)
    size = (
        sa.select(sa.func.sum(tables.File.size))
        .select_from(held)
        .join(tables.File, tables.File.sha256 == held.sha256)
        .where(held.template_id == tables.Template.id)
        .scalar_subquery()
    )
    query = (
        sa.select(
            number,
            tables.Template.id,
            tables.Template.name,
            tables.Template.deleted_at,
            tables.Template.bin_days,
            size,
            tables.Version.sha256,
            people.may_delete(account),
            tables.Person.name,
        )
        .select_from(tables.Template)
        .outerjoin(tables.Person)
        .outerjoin(
            tables.Version,
            sa.and_(
                tables.Version.template_id == tables.Template.id,
                tables.Version.number == tables.Template.current_version,
            ),
        )
        .where(tables.Template.deleted_at.is_not(None))
        .order_by(tables.Template.deleted_at.desc(), tables.Template.id.desc())
    )
    # A template in the recycle bin has a time and a count, which the tables
    # check, and `_entry` leaves out a row that does not.
    return typing.cast(
        "sa.Select[int | None, str, str, str, int, int, str, bool, str | None]",
        query,
    )


def _entry(
    row: sa.Row[int | None, str, str, str, int, int, str, bool, str | None],
    days_left: Callable[[int], int],
) -> api_models.DeletedTemplate | None:
    (
        number,
        identifier,
        name,
        deleted_at,
        days,
        size,
        sha256,
        allowed,
        uploader,
    ) = row
    try:
        return api_models.DeletedTemplate.model_validate(
            {
                "id": identifier,
                "may_delete": allowed,
                "uploaded_by": uploader,
                "name": name,
                "deleted_at": deleted_at,
                "days_left": days_left(days),
                "size": size,
                "sha256": sha256,
            }
        )
    except (TypeError, ValueError) as error:
        # The row holds private text, which its error may quote.
        # A database without row numbers can only be asked by the ID.
        which = (
            f"with the id {operations.shown_id(identifier)!r:.38}"
            if number is None
            else f"in row {number}"
        )
        _LOGGER.warning(
            "The recycle bin leaves out the template %s, which cannot be read:"
            " %s",
            which,
            type(error).__name__,
        )
        return None


class Bin:
    """The recycle bin of one database."""

    def __init__(self, database: operations.Database) -> None:
        """Sets whose recycle bin it is.

        Args:
            database: The library's database.
        """
        self._database = database

    def move(
        self,
        identifier: uuid.UUID,
        time: datetime.datetime,
        account: values.Account | None = None,
    ) -> bool:
        """Moves a template to the recycle bin, unless it is there already.

        Args:
            identifier: The template's ID.
            time: When, in UTC.
            account: The signed-in account, if enabled.

        Returns:
            True if the template is in the recycle bin now, and False if there
            is none with this ID.
        """
        this = tables.Template.id == str(identifier)
        change = (
            sa.update(tables.Template)
            .where(this, tables.Template.deleted_at.is_(None))
            .values(
                deleted_at=time.isoformat(timespec="microseconds"),
                bin_days=0,
                bin_day_counted=time.date().isoformat(),
            )
        )
        with self._database.writing() as session:
            people.require_delete(session, identifier, account)
            if self._database.revoke is not None:
                self._database.revoke(identifier)
            session.execute(change, execution_options=_NO_SYNC)
            found = sa.select(tables.Template.id).where(this)
            return session.scalar(found) is not None

    def entries(
        self,
        days_left: Callable[[int], int],
        account: values.Account | None = None,
    ) -> list[api_models.DeletedTemplate]:
        """Lists what can be read of the recycle bin, and logs each other row.

        Args:
            account: The signed-in account, if enabled.
            days_left: Turns the dates counted for a template into the days
                that it still has.

        Returns:
            The templates, the one that was deleted last first.
        """
        with self._database.reading() as session:
            self._database.adapter.read_text_as_bytes(session)
            number = self._database.adapter.template_row_number()
            found = session.execute(_entries(number, account)).all()
        entries = (_entry(row, days_left) for row in found)
        return [entry for entry in entries if entry is not None]

    def restore(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> api_models.Template | None:
        """Brings a template back, if it is in the recycle bin.

        It gets a number behind its name if a template in the gallery has that
        name. Nobody can take the name in between.

        Returns:
            The template as it is in the gallery, or None if there is none with
            this ID.
        """
        this = tables.Template.id == str(identifier)
        state = sa.select(
            tables.Template.name, tables.Template.deleted_at
        ).where(this)
        with self._database.writing() as session:
            row = session.execute(state).first()
            if row is None:
                return None
            name, deleted_at = row
            if deleted_at is not None:
                _bring_back(session, identifier, name)
            query = rows.current_templates(account).where(this)
            return rows.template(session.execute(query).one())

    def remove(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> list[str] | None:
        """Removes a template in the recycle bin, with all its versions.

        Returns:
            The fingerprints of the files that it used, or None if the recycle
            bin has no template with this ID.
        """
        binned = (
            tables.Template.id == str(identifier),
            tables.Template.deleted_at.is_not(None),
        )
        used = (
            sa.select(tables.Version.sha256)
            .join(
                tables.Template,
                tables.Template.id == tables.Version.template_id,
            )
            .where(*binned)
        )
        with self._database.writing() as session:
            people.require_delete(session, identifier, account)
            files = list(session.scalars(used))
            removed = (
                session.connection()
                .execute(sa.delete(tables.Template).where(*binned))
                .rowcount
            )
            if removed:
                people.forget_unused(session)
        return files if removed else None

    def count_day(
        self, read_today: Callable[[], datetime.date], kept_days: int
    ) -> int:
        """Counts a date, and removes what has been there for too many.

        A template gets one more day if the date differs from the one that was
        counted for it last. Counting and removing are one change, so nothing
        is restored in between.

        Args:
            read_today: Gives the date. It is asked once nothing else can
                change the library, so no date that was counted meanwhile
                gives way to an older one.
            kept_days: A template with more days than this is removed.

        Returns:
            How many templates were removed. Their files are still there.
        """
        with self._database.writing() as session:
            today = read_today().isoformat()
            session.execute(
                sa.update(tables.Template)
                .where(
                    tables.Template.deleted_at.is_not(None),
                    tables.Template.bin_day_counted != today,
                )
                .values(
                    bin_days=tables.Template.bin_days + 1,
                    bin_day_counted=today,
                ),
                execution_options=_NO_SYNC,
            )
            removed = (
                session.connection()
                .execute(
                    sa.delete(tables.Template).where(
                        tables.Template.deleted_at.is_not(None),
                        tables.Template.bin_days > kept_days,
                    )
                )
                .rowcount
            )
            if removed:
                people.forget_unused(session)
            return removed


def _bring_back(session: orm.Session, identifier: uuid.UUID, name: str) -> None:
    free = template_names.free(
        name, lambda wanted: operations.has_name(session, wanted)
    )
    session.execute(
        sa.update(tables.Template)
        .where(tables.Template.id == str(identifier))
        .values(
            name=free,
            name_key=template_names.name_key(free),
            deleted_at=None,
            bin_days=None,
            bin_day_counted=None,
        ),
        execution_options=_NO_SYNC,
    )
