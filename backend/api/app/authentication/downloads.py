"""Reserves generation capacity until the owning session's transfer ends."""

import asyncio
from collections.abc import Iterator
import contextlib
import dataclasses
import uuid

from app.authentication import places
from app.authentication import registry
from app.processing import document_maker

CLAIM_SECONDS = 15
SEND_SECONDS = 60
_OWN_FULL = (
    "You already have several downloads in progress. Wait for one to finish, "
    "then try again."
)


@dataclasses.dataclass(frozen=True, repr=False)
class File:
    """One result ready for a native download."""

    data: bytes
    media_type: str
    disposition: str


@dataclasses.dataclass(eq=False, repr=False)
class Output:
    """One place occupied by generation, a pending claim or a transfer."""

    owner: registry.Session
    identifier: str = dataclasses.field(
        default_factory=lambda: str(uuid.uuid4())
    )
    deadline: float = 0
    file: File | None = None
    claimed: asyncio.Event = dataclasses.field(default_factory=asyncio.Event)


class Outputs:
    """Tracks signed-in outputs on the application's event loop."""

    def __init__(self, per_person: int, overall: int) -> None:
        """Starts with no active outputs.

        Args:
            per_person: The most outputs in progress for one account.
            overall: The most outputs in progress for the installation.
        """
        self._places = places.Places(
            per_person, overall, _OWN_FULL, document_maker.BUSY[1]
        )
        self._pending: dict[str, Output] = {}

    @contextlib.contextmanager
    def reserve(self, owner: registry.Session) -> Iterator[Output]:
        """Holds a place until release or cancellation of the POST.

        Yields:
            The operation, whose slot passes to the GET on claim.

        Raises:
            errors.RefusedError: A limit of outputs is reached.
        """
        self._places.take(owner.person.account_tag)
        output = Output(owner)
        try:
            yield output
        finally:
            self.withdraw(output)
            if not output.claimed.is_set():
                self.finish(output)

    def publish(self, output: Output) -> None:
        """Offers the file for a limited time."""
        output.deadline = asyncio.get_running_loop().time() + CLAIM_SECONDS
        self._pending[output.identifier] = output

    def withdraw(self, output: Output) -> None:
        """Removes an unclaimed file."""
        self._pending.pop(output.identifier, None)
        output.file = None

    def claim(
        self, identifier: str, owner: registry.Session
    ) -> tuple[Output, File] | None:
        """Returns the file once, under the live session lock."""
        output = self._pending.get(identifier)
        if (
            not output
            or output.owner is not owner
            or asyncio.get_running_loop().time() >= output.deadline
            or not output.file
        ):
            return None
        file = output.file
        self.withdraw(output)
        output.claimed.set()
        return output, file

    def finish(self, output: Output) -> None:
        """Releases the place after the last send or a failed request."""
        self._places.give_back(output.owner.person.account_tag)
