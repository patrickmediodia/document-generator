"""The operations on templates and the list of their files."""

from collections.abc import Callable, Iterator
import contextlib
import json
import logging
import threading
import uuid

import sqlalchemy as sa
from sqlalchemy import exc
from sqlalchemy import orm

from app import api_models
from app.library import template_names
from app.library.database import adapter
from app.library.database import people
from app.library.database import rows
from app.library.database import tables
from app.library.database import values

_LOGGER = logging.getLogger("uvicorn.error")


def _in_use(session: orm.Session) -> set[str]:
    """Asks the tables themselves which files something uses, without an index.

    Returns:
        Their fingerprints.
    """
    # SQLite would answer from the index, which may be damaged.
    query = sa.select(tables.Version.sha256).suffix_with(
        "NOT INDEXED", dialect="sqlite"
    )
    return set(session.scalars(query))


def used_files(session: orm.Session) -> list[values.StoredFile]:
    """Reads which files something uses, and so must be there.

    Returns:
        The files.
    """
    used = _in_use(session)
    query = sa.select(tables.File.sha256, tables.File.size)
    return [
        values.StoredFile(sha256, size)
        for sha256, size in session.execute(query)
        if sha256 in used
    ]


def count_templates(session: orm.Session) -> int:
    """Counts the templates.

    Returns:
        Their number.
    """
    query = sa.select(sa.func.count()).select_from(tables.Template)
    return session.execute(query).scalar_one()


def _summary(
    row: sa.Row[str, str, str, str, str, bool, str | None],
) -> api_models.TemplateSummary | None:
    identifier, name, uploaded_at, sha256, fields, allowed, uploader = row
    try:
        return api_models.TemplateSummary.model_validate(
            {
                "id": identifier,
                "may_delete": allowed,
                "uploaded_by": uploader,
                "name": name,
                "uploaded_at": uploaded_at,
                "sha256": sha256,
                "field_count": len(json.loads(fields)),
            }
        )
    except (RecursionError, TypeError, ValueError) as error:
        # The error itself may quote what the row holds, which is private.
        _LOGGER.warning(
            "The list leaves out the template with id %.38r, which cannot be"
            " read: %s",
            shown_id(identifier),
            type(error).__name__,
        )
        return None


def shown_id(identifier: object) -> str:
    """Shows an ID as a log may have it, also one that is damaged.

    Args:
        identifier: The ID as the database gave it, which may be bytes.

    Returns:
        It as text.
    """
    if isinstance(identifier, bytes):
        return identifier.decode(errors="replace")
    return str(identifier)


def has_name(session: orm.Session, name: str) -> bool:
    """Looks for a template in the gallery with this name.

    Returns:
        True if one has it, compared as names are.
    """
    return _with_name_key(session, template_names.name_key(name)) is not None


def _with_name_key(
    session: orm.Session, key: str
) -> api_models.TemplateName | None:
    query = sa.select(tables.Template.id, tables.Template.name).where(
        tables.Template.name_key == key,
        tables.Template.deleted_at.is_(None),
    )
    row = session.execute(query).first()
    if row is None:
        return None
    identifier, name = row
    return api_models.TemplateName.model_validate(
        {
            "id": identifier,
            "name": name,
        }
    )


def _binned(
    session: orm.Session, identifier: uuid.UUID
) -> values.Binned | None:
    """Looks for a template in the recycle bin. Its details are not read.

    Returns:
        What is known of it, or None if the recycle bin has no such template.
    """
    query = sa.select(tables.Template.name_key).where(
        tables.Template.id == str(identifier),
        tables.Template.deleted_at.is_not(None),
    )
    key = session.scalar(query)
    if key is None:
        return None
    return values.Binned(_with_name_key(session, key))


class Change:
    """What one block of `Database.change` can do with its file.

    Each method has sent its statements to the database when it returns.
    """

    def __init__(
        self, session: orm.Session, database: adapter.Adapter, sha256: str
    ) -> None:
        """Sets what is changed.

        Args:
            session: A session that holds the write lock.
            database: The database that it is on.
            sha256: The fingerprint of the file.
        """
        self._session = session
        self._database = database
        self._sha256 = sha256

    def announce(self, size: int) -> None:
        """Records that the file may be on the disk from now on."""
        if not self.is_announced():
            self._session.add(tables.File(sha256=self._sha256, size=size))
            self._session.flush()

    def is_announced(self) -> bool:
        """Looks for the record of the file.

        Returns:
            True if the file may be on the disk.
        """
        query = sa.select(tables.File.sha256).where(
            tables.File.sha256 == self._sha256
        )
        return self._session.scalar(query) is not None

    def total_size(self) -> int:
        """Adds up the files that may be on the disk, used or not.

        Returns:
            Their bytes.
        """
        total = sa.select(sa.func.sum(tables.File.size))
        # Without a row there is no sum.
        return int(self._session.scalar(total) or 0)

    def template_with_file(
        self,
        account: values.Account | None = None,
    ) -> api_models.Template | api_models.StoredTemplate | None:
        """Reads the template that has this file, also in the recycle bin.

        Returns:
            The template, with when it was deleted if it is in the recycle bin,
            or None if no template has the file.
        """
        holding = orm.aliased(tables.Version)
        query = (
            rows.current_templates(account)
            .join(holding, holding.template_id == tables.Template.id)
            .where(holding.sha256 == self._sha256)
        )
        row = self._session.execute(query).first()
        if row is None:
            return None
        template = rows.template(row)
        state = sa.select(
            tables.Template.deleted_at, tables.Template.name_key
        ).where(tables.Template.id == str(template.id))
        deleted_at, key = self._session.execute(state).one()
        if deleted_at is None:
            return template
        return api_models.StoredTemplate.model_validate(
            {
                **template.model_dump(),
                "deleted_at": deleted_at,
                "same_name": _with_name_key(self._session, key),
            }
        )

    def has_name(self, name: str) -> bool:
        """Looks for a template in the gallery with this name.

        Returns:
            True if one has it, compared as names are.
        """
        return has_name(self._session, name)

    def add(
        self,
        template: api_models.Template,
        account: values.Account | None = None,
    ) -> None:
        """Adds a template that has this file, which must be announced.

        Its name must be one that no template in the gallery has.
        """
        described = template.model_dump(mode="json")
        identifier = str(template.id)
        uploaded_at = template.uploaded_at.isoformat(timespec="microseconds")
        self._session.add(
            tables.Template(
                id=identifier,
                name=template.name,
                name_key=template_names.name_key(template.name),
                updated_at=uploaded_at,
                current_version=1,
                uploaded_by=people.uploader(self._session, account),
            )
        )
        # The classes have no relationships, so the order is set here: a
        # version refers to its template at once.
        self._session.flush()
        self._session.add(
            tables.Version(
                template_id=identifier,
                number=1,
                uploaded_at=uploaded_at,
                fields=json.dumps(described["fields"]),
                notices=json.dumps(described["notices"]),
                sha256=self._sha256,
            )
        )
        self._session.flush()

    def require_sound(self) -> None:
        """Refuses a damaged database, before a file is removed.

        Raises:
            UnreadableDatabaseError: The database is damaged.
        """
        self._database.require_sound(self._session)

    def forget_file(self) -> bool:
        """Removes the record of the file, unless something uses the file.

        Nothing may follow a refusal in the same block: not every database can
        carry on after one.

        Returns:
            True if the record was removed now, so that the file may go.

        Raises:
            IntegrityError: Something but a reference refused the removal.
        """
        # The reference is checked with an index, which may be damaged. So the
        # tables themselves are asked too.
        if self._sha256 in _in_use(self._session):
            return False
        try:
            # The connection's answer says how many rows went.
            result = self._session.connection().execute(
                sa.delete(tables.File).where(tables.File.sha256 == self._sha256)
            )
        except exc.IntegrityError as error:
            if not self._database.is_refused_by_a_reference(error.orig):
                raise
            return False
        return result.rowcount == 1


class Held:
    """What can be done while nobody else changes the library."""

    def __init__(self, session: orm.Session, database: adapter.Adapter) -> None:
        """Sets what is held.

        Args:
            session: A session that holds the write lock.
            database: The database that it is on.
        """
        self._session = session
        self._database = database

    def used_files(self) -> list[values.StoredFile]:
        """Reads which files something uses.

        Returns:
            The files.
        """
        return used_files(self._session)

    def require_sound(self) -> None:
        """Refuses a damaged database, before a file is removed.

        Raises:
            UnreadableDatabaseError: The database is damaged.
        """
        self._database.require_sound(self._session)

    def named_files(self) -> set[str]:
        """Reads every file that a record or a template names.

        Returns:
            Their fingerprints.
        """
        recorded = self._session.scalars(sa.select(tables.File.sha256))
        return set(recorded) | _in_use(self._session)


class Database:
    """Reads and writes the details of one library.

    A read ends before its method returns, so that nobody else waits while the
    caller opens a file or sends an answer. Only `look` lasts as long as its
    block, at a start.
    """

    def __init__(
        self,
        database: adapter.Adapter,
        *,
        revoke: Callable[[uuid.UUID], None] | None = None,
    ) -> None:
        """Sets which database is used.

        Args:
            database: Opens it, and does what only it can.
            revoke: Retires a running gallery job before a move.
        """
        self.adapter = database
        self.revoke = revoke
        # A database's own waiting is not first come, first served.
        self._changing = threading.Lock()

    def reading(self) -> contextlib.AbstractContextManager[orm.Session]:
        """Runs a block that only reads.

        Returns:
            The block's context, which gives a session.
        """
        return self.adapter.transaction()

    @contextlib.contextmanager
    def writing(self) -> Iterator[orm.Session]:
        """Runs a block while nobody else changes the library.

        Yields:
            A session. All that the block does is saved when it ends, or
            nothing if it raises.

        Raises:
            StorageError: The database cannot be read or written.
        """
        # A block that raises must not be saved, and is not: the transaction
        # commits only after its yield returns.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self._changing, self.adapter.transaction(write=True) as session:
            yield session

    def look(self) -> contextlib.AbstractContextManager[values.Contents]:
        """Looks at the database before anything is created.

        Returns:
            The block's context, which gives what it holds.
        """
        return self.adapter.look()

    def prepare(self) -> None:
        """Creates what a new library needs."""
        self.adapter.prepare()

    def rename_uploader(self, account: values.Account) -> None:
        """Updates the name of a returning uploader."""
        with self.writing() as session:
            people.rename(session, account)

    def summaries(
        self, account: values.Account | None = None
    ) -> list[api_models.TemplateSummary]:
        """Lists the templates that can be read, and logs each other row.

        Returns:
            Their summaries, newest first.
        """
        # A template whose version is missing is logged, not left out.
        query = (
            sa.select(
                tables.Template.id,
                tables.Template.name,
                tables.Version.uploaded_at,
                tables.Version.sha256,
                tables.Version.fields,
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
            .where(tables.Template.deleted_at.is_(None))
            .order_by(
                tables.Template.updated_at.desc(), tables.Template.id.desc()
            )
        )
        with self.reading() as session:
            self.adapter.read_text_as_bytes(session)
            found = session.execute(query).all()
        summaries = (_summary(row) for row in found)
        return [summary for summary in summaries if summary is not None]

    def get(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> api_models.Template | values.Binned | None:
        """Reads one template.

        Returns:
            The template, that it is in the recycle bin, or None if there is
            none with this ID.
        """
        query = rows.current_templates(account).where(
            tables.Template.id == str(identifier)
        )
        with self.reading() as session:
            if binned := _binned(session, identifier):
                return binned
            row = session.execute(query).first()
            return None if row is None else rows.template(row)

    def file_of(
        self, identifier: uuid.UUID
    ) -> values.StoredFile | values.Binned | None:
        """Reads which file a template has.

        Returns:
            The file, that the template is in the recycle bin, or None if there
            is no template with this ID.
        """
        query = (
            sa.select(tables.File.sha256, tables.File.size)
            .select_from(tables.Template)
            .join(
                tables.Version,
                sa.and_(
                    tables.Version.template_id == tables.Template.id,
                    tables.Version.number == tables.Template.current_version,
                ),
            )
            .join(tables.File, tables.File.sha256 == tables.Version.sha256)
            .where(tables.Template.id == str(identifier))
        )
        with self.reading() as session:
            if binned := _binned(session, identifier):
                return binned
            row = session.execute(query).first()
            return None if row is None else values.StoredFile(*row)

    @contextlib.contextmanager
    def change(self, sha256: str) -> Iterator[Change]:
        """Changes what uses one file, while nobody else does.

        Args:
            sha256: The fingerprint of the file.

        Yields:
            What can be done. All of it is saved when the block ends, or
            nothing if the block raises.

        Raises:
            StorageError: The database cannot be read or written.
        """
        # A block that raises must not be saved, and `writing` sees to that.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self.writing() as session:
            yield Change(session, self.adapter, sha256)

    def used_files(self) -> list[values.StoredFile]:
        """Reads which files something uses.

        Returns:
            The files.
        """
        with self.reading() as session:
            return used_files(session)

    @contextlib.contextmanager
    def held(self) -> Iterator[Held]:
        """Keeps everybody else from changing the library.

        People can still read it.

        Yields:
            What can be done meanwhile.

        Raises:
            StorageError: The database cannot be read.
        """
        # Nothing is written, so there is nothing that a block that raises
        # could save.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self.writing() as session:
            yield Held(session, self.adapter)

    def unused_files(self) -> list[str]:
        """Finds the records of files that nothing uses.

        The database is checked before its answer is believed. That takes long
        in a large library, so it is done only if there is an answer.

        Returns:
            Their fingerprints.

        Raises:
            UnreadableDatabaseError: There may be some, and the database is
                damaged.
        """
        using = sa.select(tables.Version).where(
            tables.Version.sha256 == tables.File.sha256
        )
        query = sa.select(tables.File.sha256).where(~using.exists())
        with self.reading() as session:
            if session.scalar(query.limit(1)) is None:
                return []
        with self.writing() as session:
            self.adapter.require_sound(session)
            return list(session.scalars(query))
