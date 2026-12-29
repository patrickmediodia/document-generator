"""Runs the database's operations on Postgres, which the app does not ship."""

from collections.abc import Iterator
import contextlib
import uuid

import sqlalchemy as sa
from sqlalchemy import exc
from sqlalchemy import orm

from app import errors
from app.library.database import operations
from app.library.database import tables
from app.library.database import values

# Postgres' code for a row that something refers to.
_FOREIGN_KEY_VIOLATION = "23503"
_LOCK_TIMEOUT_MILLISECONDS = 5000


class Adapter:
    """A schema of its own in a Postgres database."""

    def __init__(self, url: str, schema: str) -> None:
        """Sets where the library is.

        Args:
            url: The database, as SQLAlchemy takes it.
            schema: The schema, which must exist.
        """
        self._engine = sa.create_engine(
            url,
            connect_args={
                "options": f"-csearch_path={schema}"
                f" -clock_timeout={_LOCK_TIMEOUT_MILLISECONDS}"
            },
            poolclass=sa.NullPool,
            hide_parameters=True,
        )

    @contextlib.contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[orm.Session]:
        """Runs one transaction, as `adapter.Adapter` says.

        Yields:
            The session.

        Raises:
            StorageError: Postgres refuses. Its own text may quote a row, so
                only the kind of error is kept.
        """
        try:
            with self._engine.connect() as connection:
                # A read sees one state of the library, as with SQLite. A
                # write must see what was saved while it waited for its turn.
                if not write:
                    connection.execution_options(
                        isolation_level="REPEATABLE READ"
                    )
                with orm.Session(connection) as session, session.begin():
                    if write:
                        turn = sa.func.hashtext(sa.func.current_schema())
                        lock = sa.func.pg_advisory_xact_lock(turn)
                        session.execute(sa.select(lock))
                    yield session
        except exc.SQLAlchemyError as error:
            raise errors.StorageError(type(error).__name__) from None

    @contextlib.contextmanager
    def look(self) -> Iterator[values.Contents]:
        """Looks at the database while nothing can be removed from it.

        Yields:
            What it holds.
        """
        # Nothing is written, so there is nothing that a block that raises
        # could save.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self.transaction(write=True) as session:
            blank = not sa.inspect(session.connection()).has_table("templates")
            yield values.Contents(
                is_blank=blank,
                has_template=not blank
                and operations.count_templates(session) > 0,
            )

    def prepare(self) -> None:
        """Creates the tables that are missing, from the classes."""
        with self.transaction(write=True) as session:
            tables.Base.metadata.create_all(session.connection())

    def require_sound(self, session: orm.Session) -> None:
        """Trusts Postgres, which has no check that the app can ask for."""

    def read_text_as_bytes(self, session: orm.Session) -> None:
        """Does nothing, as Postgres holds only valid text."""

    def template_row_number(self) -> sa.ColumnElement[int | None]:
        """Gives no number, as Postgres numbers no rows.

        Returns:
            An empty column.
        """
        return sa.literal_column("NULL", sa.Integer)

    def is_refused_by_a_reference(self, error: BaseException | None) -> bool:
        """Tells the driver's error for removing what something refers to.

        Returns:
            True if a reference refused it, and nothing else.
        """
        return getattr(error, "sqlstate", None) == _FOREIGN_KEY_VIOLATION


@contextlib.contextmanager
def own_schema(url: str) -> Iterator[str]:
    """Makes a schema that one test has to itself.

    Yields:
        Its name. It is dropped with all that it holds.
    """
    name = f"test_{uuid.uuid4().hex}"
    engine = sa.create_engine(url, poolclass=sa.NullPool)
    with engine.begin() as connection:
        connection.execute(sa.schema.CreateSchema(name))
    try:
        yield name
    finally:
        with engine.begin() as connection:
            connection.execute(sa.schema.DropSchema(name, cascade=True))
