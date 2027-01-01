"""Counts the places that each person and the whole installation have taken."""

import collections
from collections.abc import Iterator
import contextlib

from app import api_models
from app import errors


class Places:
    """Limits what one person, and everyone together, can have in progress.

    Only the application's event loop may use it.
    """

    def __init__(
        self,
        per_person: int,
        overall: int,
        own_full: str,
        all_full: str,
    ) -> None:
        """Starts with every place free.

        Args:
            per_person: The most places that one person holds.
            overall: The most places that are held together.
            own_full: The refusal at the person's own limit.
            all_full: The refusal at the installation's limit, which must say
                nothing about anyone.
        """
        self._per_person = per_person
        self._overall = overall
        self._own_full = own_full
        self._all_full = all_full
        self._taken: collections.Counter[str] = collections.Counter()

    def take(self, person: str) -> None:
        """Takes one place for a person.

        Raises:
            errors.RefusedError: The person's limit, checked first, or the
                installation's is reached.
        """
        if self._taken[person] >= self._per_person:
            raise errors.RefusedError(
                api_models.ErrorCode.SERVER_BUSY, self._own_full
            )
        if self._taken.total() >= self._overall:
            raise errors.RefusedError(
                api_models.ErrorCode.SERVER_BUSY, self._all_full
            )
        self._taken[person] += 1

    @contextlib.contextmanager
    def hold(self, person: str) -> Iterator[None]:
        """Holds one of a person's places for a block.

        Yields:
            Nothing. The place is free again after the block.

        Raises:
            errors.RefusedError: A limit is reached.
        """
        self.take(person)
        try:
            yield
        finally:
            self.give_back(person)

    def give_back(self, person: str) -> None:
        """Frees one place that the person holds."""
        self._taken[person] -= 1
        if not self._taken[person]:
            del self._taken[person]
