"""Tests the work queue's rules on random sequences of events.

Hypothesis picks what happens next: uploads arrive, send their bodies, are
checked, leave or wait. The rules are checked after each step, and every place
and turn must be free again at the end.
"""

import asyncio
from collections.abc import Callable

import controlled_time
import hypothesis
from hypothesis import stateful
from hypothesis import strategies as st
import queue_uploads

from app import api_models
from app.processing import upload_queue
from app.processing import uploads
from app.processing import work_queue

_WAIT_SECONDS = 10.0


class _Queue(stateful.RuleBasedStateMachine):
    """A queue, its uploads and what can happen to them."""

    # Set for each pair of numbers.
    places: int
    turns: int

    def __init__(self) -> None:
        super().__init__()
        self.loop = controlled_time.Loop()
        self.queue = self._do(
            lambda: upload_queue.UploadQueue(
                work_queue.WorkQueue(
                    at_once=self.turns,
                    places=self.places,
                    wait_seconds=_WAIT_SECONDS,
                    busy=(api_models.ErrorCode.SERVER_BUSY, "Busy."),
                )
            )
        )
        self.uploads: list[queue_uploads.Upload] = []
        # In the order their bodies arrived, and in the order checks started.
        self.sent: list[queue_uploads.Upload] = []
        self.entered: list[queue_uploads.Upload] = []

    def _do[T](self, action: Callable[[], T]) -> T:
        """Does something, then lets everything that is ready run.

        Returns:
            What the action returned.
        """

        async def run() -> T:
            result = action()
            for _ in range(20):
                await asyncio.sleep(0)
            return result

        return self.loop.run_until_complete(run())

    def _count(self, *stages: str) -> int:
        return sum(upload.stage in stages for upload in self.uploads)

    def _send(self, upload: queue_uploads.Upload) -> None:
        self.sent.append(upload)
        self._do(upload.send)

    def _arrive(self, *, send: bool) -> None:
        held = sum(upload.holds_place() for upload in self.uploads)
        full = held == self.places
        upload = self._do(
            lambda: queue_uploads.Upload(self.queue, self.entered)
        )
        self.uploads.append(upload)
        if full:
            # It is refused with none of its body sent.
            assert upload.stage == "refused", "a place too many"
        else:
            assert upload.holds_place(), "a free place was refused"
            if send:
                self._send(upload)

    def _pick(
        self, data: st.DataObject, *stages: str
    ) -> queue_uploads.Upload | None:
        found = [upload for upload in self.uploads if upload.stage in stages]
        return data.draw(st.sampled_from(found)) if found else None

    @stateful.rule(count=st.integers(1, 8), send=st.booleans())
    def arrive(self, count: int, send: bool) -> None:
        for _ in range(count):
            self._arrive(send=send)

    @stateful.rule(data=st.data())
    def body_arrives(self, data: st.DataObject) -> None:
        if upload := self._pick(data, "sending"):
            self._send(upload)

    @stateful.rule(data=st.data())
    def check_ends(self, data: st.DataObject) -> None:
        if upload := self._pick(data, "checking"):
            self._do(upload.end_check)

    @stateful.rule(data=st.data())
    def sender_disconnects(self, data: st.DataObject) -> None:
        if upload := self._pick(data, "sending", "waiting", "checking"):
            self._do(upload.disconnect)

    @stateful.rule(data=st.data())
    def request_is_cancelled(self, data: st.DataObject) -> None:
        if upload := self._pick(data, "sending", "waiting", "checking"):
            self._do(upload.task.cancel)

    @stateful.rule(data=st.data())
    def cancelled_as_a_check_ends(self, data: st.DataObject) -> None:
        checked = self._pick(data, "checking")
        waiter = self._pick(data, "waiting")
        if checked and waiter:

            def both() -> None:
                checked.end_check()
                waiter.task.cancel()

            self._do(both)

    @stateful.rule(data=st.data())
    def sender_disconnects_as_a_check_ends(self, data: st.DataObject) -> None:
        checked = self._pick(data, "checking")
        waiter = self._pick(data, "waiting")
        if checked and waiter:

            def both() -> None:
                checked.end_check()
                waiter.disconnect()

            self._do(both)

    @stateful.rule(seconds=st.sampled_from([1.0, 5.0, 10.0, 30.0]))
    def time_passes(self, seconds: float) -> None:
        self.loop.now += seconds
        self._do(lambda: None)

    @stateful.invariant()
    def keeps_its_limits(self) -> None:
        assert self._count("checking") <= self.turns
        assert self._count("sending", "waiting", "checking") <= self.places

    @stateful.invariant()
    def leaves_no_turn_free(self) -> None:
        assert (
            not self._count("waiting") or self._count("checking") == self.turns
        )

    @stateful.invariant()
    def keeps_no_place_for_one_who_left(self) -> None:
        assert not any(
            upload.gone and upload.stage == "waiting" for upload in self.uploads
        )

    @stateful.invariant()
    def keeps_the_order_of_arrival(self) -> None:
        order = [self.sent.index(upload) for upload in self.entered]
        assert order == sorted(order)
        assert not any(upload.checked_after_leaving for upload in self.entered)

    @stateful.invariant()
    def ends_long_waits(self) -> None:
        for upload in self.uploads:
            if upload.stage == "waiting":
                waited = self.loop.now - upload.sent_at
                assert waited < _WAIT_SECONDS
            if upload.stage == "sending":
                assert self.loop.now - upload.started_at < uploads.BODY_SECONDS

    def _cancel_all(self) -> None:
        for upload in self.uploads:
            self._do(upload.task.cancel)

    def teardown(self) -> None:
        try:
            self._cancel_all()
            first = len(self.uploads)
            for _ in range(self.places + 1):
                self._arrive(send=True)
            stages = [upload.stage for upload in self.uploads[first:]]
            assert stages == [
                *["checking"] * self.turns,
                *["waiting"] * (self.places - self.turns),
                "refused",
            ], "a place or turn was not given back"
        finally:
            self._cancel_all()
            self.loop.close()


class _Uploads(_Queue):
    """The numbers of the queue of uploads."""

    places = 16
    turns = 2


class _Documents(_Queue):
    """The numbers of the queue of documents."""

    places = 60
    turns = 10


_SETTINGS = hypothesis.settings(
    max_examples=100,
    stateful_step_count=40,
    derandomize=True,
    deadline=None,
    suppress_health_check=[hypothesis.HealthCheck.too_slow],
)
TestUploads = _Uploads.TestCase
TestUploads.settings = _SETTINGS
TestDocuments = _Documents.TestCase
TestDocuments.settings = _SETTINGS
