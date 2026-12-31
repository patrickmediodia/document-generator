"""Gives each request a free converter, in turn and within limits."""

import asyncio
import collections
from collections.abc import Callable
import dataclasses
import uuid

# Requests that can wait for a converter.
PLACES = 50
# The memory that the documents of waiting requests can take together.
WAITING_BYTES = 100 * 1024 * 1024
_CONVERTERS_PER_TEMPLATE = 2


class FullError(Exception):
    """Too many requests, or too many bytes, are waiting."""


@dataclasses.dataclass(eq=False)
class _Request[Converter]:
    template: uuid.UUID
    converter: asyncio.Future[Converter]


@dataclasses.dataclass
class Loan[Converter]:
    """A converter borrowed until it disconnects or reports ready."""

    converter: Converter
    template: uuid.UUID
    stop: asyncio.Timeout | None
    returned: asyncio.Event = dataclasses.field(default_factory=asyncio.Event)


class Dispatcher[Converter]:
    """Keeps the free converters and the requests that wait for one."""

    def __init__(self) -> None:
        """Starts with no converter and nobody waiting."""
        self._waiting: list[_Request[Converter]] = []
        self._idle: list[Converter] = []
        self._in_use: collections.Counter[uuid.UUID] = collections.Counter()
        self._connected: set[Converter] = set()
        self._waiting_bytes = 0
        self._loan: Loan[Converter] | None = None

    @property
    def available(self) -> bool:
        """Whether any converter is connected."""
        return bool(self._connected)

    def join(self, converter: Converter) -> None:
        """Counts a converter that has connected."""
        self._connected.add(converter)
        self._assign()

    def leave(self, converter: Converter) -> None:
        """Forgets a converter whose connection ended."""
        self._return(converter)
        self._connected.remove(converter)
        if converter in self._idle:
            self._idle.remove(converter)

    def offer(self, converter: Converter) -> None:
        """Takes a converter that is free."""
        self._return(converter)
        self._idle.append(converter)
        self._assign()

    def _return(self, converter: Converter) -> None:
        if self._loan and self._loan.converter is converter:
            self._loan.returned.set()
            self._loan = None

    def spare(
        self,
        template: uuid.UUID,
        accepts: Callable[[Converter], bool] = lambda _: True,
    ) -> bool:
        """Returns whether preparation could use an idle converter."""
        return (
            any(map(accepts, self._idle))
            and not self._waiting
            and self._loan is None
            and self._in_use[template] < self._per_template()
        )

    def borrow(
        self,
        template: uuid.UUID,
        stop: asyncio.Timeout,
        accepts: Callable[[Converter], bool] = lambda _: True,
    ) -> Loan[Converter] | None:
        """Returns a spare converter that a download can reclaim."""
        if not self.spare(template, accepts):
            return None
        self._in_use[template] += 1
        selected = next(filter(accepts, self._idle))
        self._idle.remove(selected)
        self._loan = Loan(selected, template, stop)
        return self._loan

    def finished(self, template: uuid.UUID) -> None:
        """Ends a template's use of a converter."""
        self._in_use[template] -= 1
        if not self._in_use[template]:
            del self._in_use[template]
        self._assign()

    def _per_template(self) -> int:
        # One template never takes every converter, unless there is only one.
        return max(1, min(_CONVERTERS_PER_TEMPLATE, len(self._connected) - 1))

    def _assign(self) -> None:
        """Gives free converters to those who waited longest and may."""
        for request in tuple(self._waiting):
            if not self._idle:
                return
            if self._in_use[request.template] < self._per_template():
                self._waiting.remove(request)
                self._in_use[request.template] += 1
                request.converter.set_result(self._idle.pop(0))

    def _withdraw(self, request: _Request[Converter]) -> None:
        """Gives up a request, and the converter that it may have got.

        A converter whose connection has ended is not free for others.
        """
        if request.converter.done():
            converter = request.converter.result()
            if converter in self._connected:
                self._idle.append(converter)
            self.finished(request.template)
        else:
            self._waiting.remove(request)

    async def take(
        self,
        template: uuid.UUID,
        deadline: float,
        *,
        size: int = 0,
        again: bool = False,
    ) -> Converter:
        """Waits for a converter for one template.

        Args:
            template: The template whose document is to be converted.
            deadline: The loop's time at which the wait ends.
            size: The bytes that the request holds while it waits.
            again: Whether the request had a converter before, and so goes
                first and is not refused for lack of a place.

        Returns:
            The converter. The template's count is given back by the
            converter's `convert`, not by the caller.

        Raises:
            FullError: There is no place to wait.
            TimeoutError: No converter became free in time.
            asyncio.CancelledError: The request was given up.
        """
        loop = asyncio.get_running_loop()
        request = _Request[Converter](template, loop.create_future())
        self._waiting.insert(0 if again else len(self._waiting), request)
        self._assign()
        if request.converter.done():
            return request.converter.result()
        full = (
            len(self._waiting) > PLACES
            or self._waiting_bytes + size > WAITING_BYTES
        )
        if full and not again:
            self._waiting.remove(request)
            raise FullError
        loan = self._loan
        if (
            loan
            and loan.stop
            and not loan.stop.expired()
            and (not self._idle or template == loan.template)
        ):
            loan.stop.reschedule(loop.time())
        self._waiting_bytes += size
        try:
            await asyncio.wait(
                [request.converter], timeout=deadline - loop.time()
            )
        except asyncio.CancelledError:
            self._withdraw(request)
            raise
        finally:
            self._waiting_bytes -= size
        if not request.converter.done():
            self._waiting.remove(request)
            raise TimeoutError
        return request.converter.result()
