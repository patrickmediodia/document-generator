"""Limits the stored previews, thumbnails and checks that members receive."""

from collections.abc import Iterator
import contextlib

from app.authentication import places

BUSY = "Many previews are being sent. Try again later."
_OWN_FULL = (
    "You already have several previews loading. Wait for one to finish, then "
    "try again."
)


class Previews:
    """Counts stored reads on the application's event loop."""

    def __init__(self, per_person: int, overall: int) -> None:
        """Starts with every place free.

        Args:
            per_person: The most reads in progress for one account.
            overall: The most reads in progress for the installation.
        """
        self._places = places.Places(per_person, overall, _OWN_FULL, BUSY)

    @contextlib.contextmanager
    def hold(self, person: str) -> Iterator[None]:
        """Holds one of a person's places for one read.

        Yields:
            Nothing. The place is free again after the block.

        Raises:
            errors.RefusedError: A limit of reads is reached.
        """
        self._places.take(person)
        try:
            yield
        finally:
            self._places.give_back(person)
