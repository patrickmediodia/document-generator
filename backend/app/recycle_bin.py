"""Offers what people can do with the recycle bin."""

from collections.abc import Callable
import datetime
import uuid

from app import api_models
from app import bin_days
from app import errors
from app import file_cleanup
from app.database import sqlite_bin

_NOT_IN_THE_BIN = (
    api_models.ErrorCode.TEMPLATE_NOT_FOUND,
    "The recycle bin has no template with this ID.",
)


def _listed(entry: sqlite_bin.Entry) -> api_models.DeletedTemplate:
    return api_models.DeletedTemplate(
        id=entry.id,
        name=entry.name,
        deleted_at=entry.deleted_at,
        days_left=bin_days.days_left(entry.counted_days),
        size=entry.size,
        sha256=entry.sha256,
    )


class RecycleBin:
    """Deletes, lists, restores and removes templates."""

    def __init__(
        self,
        database: sqlite_bin.Bin,
        cleanup: file_cleanup.FileCleanup,
        clock: Callable[[], datetime.datetime],
    ) -> None:
        """Sets what the recycle bin is made of.

        Args:
            database: The templates that are in it.
            cleanup: Removes the files of what is deleted for good.
            clock: Gives the time of deletion.
        """
        self._database = database
        self._cleanup = cleanup
        self._clock = clock

    def move(self, identifier: uuid.UUID) -> None:
        """Deletes a template to the recycle bin, if it is not there yet.

        Raises:
            errors.RefusedError: There is no such template.
        """
        time = self._clock().astimezone(datetime.UTC)
        if not self._database.move(identifier, time):
            raise errors.RefusedError(*errors.TEMPLATE_NOT_FOUND)

    def entries(self) -> list[api_models.DeletedTemplate]:
        """Lists the recycle bin.

        Returns:
            Every readable template, the one that was deleted last first.
        """
        return [_listed(entry) for entry in self._database.entries()]

    def restore(self, identifier: uuid.UUID) -> api_models.Template:
        """Brings a template back to the gallery, if it is not there yet.

        Returns:
            The template, whose name may have a number now.

        Raises:
            errors.RefusedError: There is no such template.
        """
        template = self._database.restore(identifier)
        if template is None:
            raise errors.RefusedError(*errors.TEMPLATE_NOT_FOUND)
        return template

    def delete_for_good(self, identifier: uuid.UUID) -> None:
        """Removes a template in the recycle bin, and its files.

        A file that cannot be removed now is left for the next count of days.

        Raises:
            errors.RefusedError: The recycle bin has no such template.
        """
        files = self._database.remove(identifier)
        if files is None:
            raise errors.RefusedError(*_NOT_IN_THE_BIN)
        for sha256 in files:
            self._cleanup.remove(sha256)
