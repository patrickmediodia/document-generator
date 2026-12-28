"""Says what the operations need from the database that they run on."""

import contextlib
import typing

import sqlalchemy as sa
from sqlalchemy import orm

from app.library.database import values


class Adapter(typing.Protocol):
    """One database, as far as it differs from others."""

    def transaction(
        self, *, write: bool = False
    ) -> contextlib.AbstractContextManager[orm.Session]:
        """Runs one transaction, which is saved when the block ends.

        A block that raises saves nothing. Every error of the database is
        raised as a `StorageError` that quotes nothing that a row holds.

        Args:
            write: Keeps every other writing transaction out until it ends.
                It waits for one that another process or thread runs.

        Returns:
            The block's context, which gives a session.
        """

    def look(self) -> contextlib.AbstractContextManager[values.Contents]:
        """Looks at the database before anything is created.

        Returns:
            The block's context, which gives what it holds. No template can be
            removed until the block ends.
        """

    def prepare(self) -> None:
        """Creates what a new library needs."""

    def require_sound(self, session: orm.Session) -> None:
        """Refuses a damaged database, before a file is removed.

        Raises:
            UnreadableDatabaseError: It is damaged.
        """

    def read_text_as_bytes(self, session: orm.Session) -> None:
        """Lets text arrive as bytes, if it may be no UTF-8.

        Then a row whose text is damaged fails by itself and not the whole
        query. A database that holds only valid text does nothing.
        """

    def template_row_number(self) -> sa.ColumnElement[int | None]:
        """Says where in its table a template's row is, to name it in a log.

        Returns:
            The column, which is empty on a database that numbers no rows.
        """

    def is_refused_by_a_reference(self, error: BaseException | None) -> bool:
        """Tells the driver's error for removing what something refers to.

        Returns:
            True if a reference refused it, and nothing else.
        """
