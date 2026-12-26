"""Changes and reads the templates of the recycle bin in SQLite.

A template is in the recycle bin while `deleted_at`, `bin_days` and
`bin_day_counted` are filled. Its file stays where it is.
"""

from collections.abc import Callable
import datetime
import logging
import sqlite3
import uuid

from app import api_models
from app.library import template_names
from app.library.database import sqlite
from app.library.database import sqlite_rows

_LOGGER = logging.getLogger("uvicorn.error")


# Text arrives as bytes, so that one that is not UTF-8 fails its own row and
# not the whole query.
_ENTRIES = (
    "SELECT templates.rowid, templates.id, templates.name,"
    " templates.deleted_at, templates.bin_days,"
    " (SELECT sum(files.size) FROM versions AS held JOIN files USING (sha256)"
    " WHERE held.template_id = templates.id), versions.sha256"
    " FROM templates LEFT JOIN versions ON versions.template_id = templates.id"
    " AND versions.number = templates.current_version"
    " WHERE templates.deleted_at IS NOT NULL"
    " ORDER BY templates.deleted_at DESC, templates.id DESC"
)


def _entry(
    row: tuple[int, bytes, bytes, bytes, int, int, bytes],
    days_left: Callable[[int], int],
) -> api_models.DeletedTemplate | None:
    number, identifier, name, deleted_at, days, size, sha256 = row
    try:
        return api_models.DeletedTemplate.model_validate(
            {
                "id": identifier,
                "name": name,
                "deleted_at": deleted_at,
                "days_left": days_left(days),
                "size": size,
                "sha256": sha256,
            }
        )
    except (TypeError, ValueError) as error:
        # The row holds private text, which its error may quote.
        _LOGGER.warning(
            "The recycle bin leaves out the template in row %d, which cannot"
            " be read: %s",
            number,
            type(error).__name__,
        )
        return None


class Bin:
    """The recycle bin of one database."""

    def __init__(self, database: sqlite.Database) -> None:
        """Sets whose recycle bin it is.

        Args:
            database: The library's database.
        """
        self._database = database

    def move(self, identifier: uuid.UUID, time: datetime.datetime) -> bool:
        """Moves a template to the recycle bin, unless it is there already.

        Args:
            identifier: The template's ID.
            time: When, in UTC.

        Returns:
            True if the template is in the recycle bin now, and False if there
            is none with this ID.
        """
        with self._database.writing() as connection:
            connection.execute(
                "UPDATE templates SET deleted_at = ?, bin_days = 0,"
                " bin_day_counted = ? WHERE id = ? AND deleted_at IS NULL",
                (
                    time.isoformat(timespec="microseconds"),
                    time.date().isoformat(),
                    str(identifier),
                ),
            )
            row = connection.execute(
                "SELECT 1 FROM templates WHERE id = ?", (str(identifier),)
            ).fetchone()
            return row is not None

    def entries(
        self, days_left: Callable[[int], int]
    ) -> list[api_models.DeletedTemplate]:
        """Lists what can be read of the recycle bin, and logs each other row.

        Args:
            days_left: Turns the dates counted for a template into the days
                that it still has.

        Returns:
            The templates, the one that was deleted last first.
        """
        with self._database.reading() as connection:
            connection.text_factory = bytes
            rows = connection.execute(_ENTRIES).fetchall()
        entries = (_entry(row, days_left) for row in rows)
        return [entry for entry in entries if entry is not None]

    def restore(self, identifier: uuid.UUID) -> api_models.Template | None:
        """Brings a template back, if it is in the recycle bin.

        It gets a number behind its name if a template in the gallery has that
        name. Nobody can take the name in between.

        Returns:
            The template as it is in the gallery, or None if there is none with
            this ID.
        """
        with self._database.writing() as connection:
            row = connection.execute(
                "SELECT name, deleted_at FROM templates WHERE id = ?",
                (str(identifier),),
            ).fetchone()
            if row is None:
                return None
            name, deleted_at = row
            if deleted_at is not None:
                _bring_back(connection, identifier, name)
            return sqlite_rows.template(
                connection.execute(
                    f"{sqlite.TEMPLATE_QUERY} WHERE templates.id = ?",
                    (str(identifier),),
                ).fetchone()
            )

    def remove(self, identifier: uuid.UUID) -> list[str] | None:
        """Removes a template in the recycle bin, with all its versions.

        Returns:
            The fingerprints of the files that it used, or None if the recycle
            bin has no template with this ID.
        """
        with self._database.writing() as connection:
            rows = connection.execute(
                "SELECT versions.sha256 FROM versions JOIN templates"
                " ON templates.id = versions.template_id"
                " WHERE templates.id = ? AND templates.deleted_at IS NOT NULL",
                (str(identifier),),
            ).fetchall()
            removed = connection.execute(
                "DELETE FROM templates WHERE id = ? AND deleted_at IS NOT NULL",
                (str(identifier),),
            ).rowcount
        return [sha256 for (sha256,) in rows] if removed else None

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
        with self._database.writing() as connection:
            today = read_today()
            connection.execute(
                "UPDATE templates SET bin_days = bin_days + 1,"
                " bin_day_counted = ?1"
                " WHERE deleted_at IS NOT NULL AND bin_day_counted <> ?1",
                (today.isoformat(),),
            )
            return connection.execute(
                "DELETE FROM templates"
                " WHERE deleted_at IS NOT NULL AND bin_days > ?",
                (kept_days,),
            ).rowcount


def _bring_back(
    connection: sqlite3.Connection, identifier: uuid.UUID, name: str
) -> None:
    free = template_names.free(
        name, lambda wanted: sqlite.has_name(connection, wanted)
    )
    connection.execute(
        "UPDATE templates SET name = ?, name_key = ?, deleted_at = NULL,"
        " bin_days = NULL, bin_day_counted = NULL WHERE id = ?",
        (free, template_names.name_key(free), str(identifier)),
    )
