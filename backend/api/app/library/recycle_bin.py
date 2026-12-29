"""Offers what people can do with the recycle bin."""

from collections.abc import Callable
import datetime
import uuid

from app import api_models
from app import errors
from app.library import bin_days
from app.library import file_cleanup
from app.library.database import bin_operations
from app.library.database import values

_NOT_IN_THE_BIN = (
    api_models.ErrorCode.TEMPLATE_NOT_FOUND,
    "The recycle bin has no template with this ID.",
)


class RecycleBin:
    """Deletes, lists, restores and removes templates."""

    def __init__(
        self,
        database: bin_operations.Bin,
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

    def move(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> None:
        """Deletes a template to the recycle bin, if it is not there yet.

        Raises:
            errors.RefusedError: There is no such template.
        """
        time = self._clock().astimezone(datetime.UTC)
        if not self._database.move(identifier, time, account):
            raise errors.RefusedError(*errors.TEMPLATE_NOT_FOUND)

    def entries(
        self, account: values.Account | None = None
    ) -> list[api_models.DeletedTemplate]:
        """Lists the recycle bin.

        Returns:
            Every readable template, the one that was deleted last first.
        """
        return self._database.entries(bin_days.days_left, account)

    def restore(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> api_models.Template:
        """Brings a template back to the gallery, if it is not there yet.

        Returns:
            The template, whose name may have a number now.

        Raises:
            errors.RefusedError: There is no such template.
        """
        template = self._database.restore(identifier, account)
        if template is None:
            raise errors.RefusedError(*errors.TEMPLATE_NOT_FOUND)
        return template

    def delete_for_good(
        self, identifier: uuid.UUID, account: values.Account | None = None
    ) -> None:
        """Removes a template in the recycle bin, and its files.

        A file that cannot be removed now is left for the next count of days.

        Raises:
            errors.RefusedError: The recycle bin has no such template.
        """
        files = self._database.remove(identifier, account)
        if files is None:
            raise errors.RefusedError(*_NOT_IN_THE_BIN)
        for sha256 in files:
            self._cleanup.remove(sha256)
