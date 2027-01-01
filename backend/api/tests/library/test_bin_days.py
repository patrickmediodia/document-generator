"""Tests how the recycle bin counts days, with a clock that the test sets."""

import asyncio
from collections.abc import Callable
import datetime
import logging
import pathlib
import threading
import time
import uuid

import apps
import bins
import controlled_time
import documents
from fastapi import testclient
import pytest
import stores

from app import errors
from app.library import file_folder
from app.library.database import bin_operations
from app.processing import hourly

_CONTENT = documents.docx(documents.paragraph("{{a}}"))


class _Bin:
    """One library with one template in its recycle bin."""

    def __init__(
        self, directory: pathlib.Path, time_of_deletion: datetime.datetime
    ) -> None:
        self.directory = directory
        self.clock = bins.Clock(time_of_deletion)
        self.store = stores.store(directory)
        self.store.prepare()
        template = stores.template(_CONTENT)
        self.identifier = self.store.add(template, _CONTENT).id
        self.sha256 = template.sha256
        bins.of(self.store, self.clock).move(self.identifier)
        self.count = bins.day_count(directory, self.clock)

    def days_left(self) -> int | None:
        entries = bins.of(self.store, self.clock).entries()
        return entries[0].days_left if entries else None

    def on(self, time_of_count: datetime.datetime) -> int | None:
        self.clock.time = time_of_count
        self.count.run()
        return self.days_left()

    def day(self, number: int) -> int | None:
        return self.on(bins.START + datetime.timedelta(days=number))


@pytest.fixture(name="library")
def _library(data_directory: pathlib.Path) -> _Bin:
    return _Bin(data_directory, bins.START)


def test_removes_after_30_full_days(library: _Bin) -> None:
    """Checks the days that are left, the 30th date and the 31st."""
    assert library.day(0) == 30
    for number in range(1, 31):
        assert library.day(number) == 30 - number

    assert library.day(31) is None
    assert not stores.file_path(library.directory, library.sha256).exists()
    assert not stores.leftovers(library.directory)


def test_a_day_is_counted_once_also_after_restarts(library: _Bin) -> None:
    """Checks a restart each hour, for 31 days."""
    hour = datetime.timedelta(hours=1)
    left: list[int | None] = []
    for number in range(31 * 24):
        library.count = bins.day_count(library.directory, library.clock)
        left.append(library.on(bins.START + number * hour))

    # It starts at noon, so the 31st new date begins 12 hours into day 30.
    assert left[30 * 24 + 11] == 0
    assert left[30 * 24 + 12] is None


@pytest.mark.parametrize(
    "wrong",
    [
        datetime.datetime(2099, 6, 1, tzinfo=datetime.UTC),
        datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC),
    ],
    ids=["future", "past"],
)
def test_a_clock_that_jumps_costs_one_day(
    library: _Bin, wrong: datetime.datetime
) -> None:
    """Checks a jump away and the jump back."""
    assert library.day(1) == 29

    assert library.on(wrong) == 28
    assert library.on(bins.START + datetime.timedelta(days=1)) == 27


def test_a_clock_in_the_past_at_deletion_costs_one_day(
    data_directory: pathlib.Path,
) -> None:
    """Checks a deletion at 1970, corrected later."""
    library = _Bin(
        data_directory, datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)
    )

    assert library.day(0) == 29


def test_days_switched_off_do_not_count(library: _Bin) -> None:
    """Checks a year without a count."""
    assert library.day(365) == 29
    assert library.day(366) == 28


def test_counting_reads_the_date_in_utc(library: _Bin) -> None:
    """Checks a clock of another zone, just before the next date in UTC."""
    zone = datetime.timezone(datetime.timedelta(hours=14))

    assert library.on(datetime.datetime(2026, 12, 2, 1, tzinfo=zone)) == 30


def test_restored_during_the_clean_up_stays(
    library: _Bin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a restore that waits for the removal, and one that beats it."""
    for number in range(1, 31):
        library.day(number)
    restoring: list[BaseException | str] = []

    def restore() -> None:
        try:
            restoring.append(
                bins.of(library.store).restore(library.identifier).name
            )
        except errors.RefusedError as error:
            restoring.append(error)

    real = bin_operations.Bin.count_day

    def restored_first(
        database: bin_operations.Bin,
        read_today: Callable[[], datetime.date],
        kept_days: int,
    ) -> int:
        restore()
        return real(database, read_today, kept_days)

    monkeypatch.setattr(bin_operations.Bin, "count_day", restored_first)

    library.day(31)

    assert restoring == ["Template"]
    assert library.store.content(library.identifier) == _CONTENT


def test_restoring_while_removing_at_once(data_directory: pathlib.Path) -> None:
    """Checks that each template is wholly there or wholly gone."""
    store = stores.store(data_directory)
    store.prepare()
    clock = bins.Clock()
    identifiers: list[uuid.UUID] = []
    for number in range(30):
        content = bytes([number]) * 100
        identifiers.append(store.add(stores.template(content), content).id)
        bins.of(store, clock).move(identifiers[-1])
    count = bins.day_count(data_directory, clock)
    stores.query(data_directory, "UPDATE templates SET bin_days = 30")
    restored: list[uuid.UUID] = []

    def restore_all() -> None:
        for identifier in identifiers:
            try:
                bins.of(store).restore(identifier)
                restored.append(identifier)
            except errors.RefusedError:
                pass

    restoring = threading.Thread(target=restore_all)
    clock.pass_days(1)
    restoring.start()
    count.run()
    restoring.join()

    assert {summary.id for summary in store.summaries()} == set(restored)
    assert not bins.of(store).entries()
    assert not stores.templates_without_their_file(data_directory)
    assert not stores.leftovers(data_directory)


def test_a_stopped_count_leaves_files_for_later(library: _Bin) -> None:
    """Checks that a shutdown is not held up by files that are left."""
    for number in range(1, 31):
        library.day(number)
    library.clock.pass_days(31)

    library.count.run(lambda: True)

    assert library.days_left() is None
    assert stores.leftovers(library.directory) == {library.sha256}
    library.count.run()
    assert not stores.leftovers(library.directory)


def test_a_full_disk_counts_nothing(
    library: _Bin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that the day is counted once there is room."""
    with monkeypatch.context() as patch:
        stores.refuse_to_save(patch)
        with pytest.raises(errors.DiskFullError):
            library.day(1)

    assert library.days_left() == 30
    assert library.day(1) == 29


def test_a_count_that_had_to_wait_reads_the_date_after_it(
    library: _Bin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks two copies around midnight, where the later one gets in first."""

    def the_other_copy() -> None:
        library.clock.pass_days(1)
        bins.day_count(library.directory, library.clock).run()

    library.clock.pass_days(1)
    stores.before_the_next_change(monkeypatch, the_other_copy)
    library.count.run()
    library.count.run()

    assert library.days_left() == 29


def _run_hours(
    loop: controlled_time.Loop,
    work: Callable[[hourly.Stopping], None],
    times: tuple[float, ...],
    turns: int = 100,
) -> None:
    """Runs `work` hourly, and sets the loop's time to each of the times.

    Each time lasts `turns` turns of the loop.
    """

    async def scenario() -> None:
        async with hourly.Hourly(work, "Work failed"):
            for now in times:
                loop.now = now
                # Lets the loop wake, and the work's thread answer.
                for _ in range(turns):
                    await asyncio.sleep(0)
                    await asyncio.to_thread(time.sleep, 0.001)

    loop.run_until_complete(scenario())
    loop.close()


def test_the_first_count_is_one_hour_after_the_start() -> None:
    """Checks each hour, on the loop's own time."""
    runs: list[float] = []
    loop = controlled_time.Loop()

    def work(_: hourly.Stopping) -> None:
        runs.append(loop.now)

    _run_hours(loop, work, (0, 3599, 3600, 3601, 7199, 7201))

    assert runs == [3600, 7201]


def test_a_clock_that_is_wrong_at_each_start_costs_nothing(
    library: _Bin,
) -> None:
    """Checks 31 mornings that start in 1970 and are right a minute later."""
    wrong = datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)
    left: list[int | None] = []
    for morning in range(1, 32):
        day = bins.START + datetime.timedelta(days=morning)
        loop = controlled_time.Loop()

        def clock(
            loop: controlled_time.Loop = loop, day: datetime.datetime = day
        ) -> datetime.datetime:
            return wrong if loop.time() < 60 else day

        count = bins.day_count(library.directory, clock)
        # Enough for the loop to wake: stopping waits for the count.
        _run_hours(loop, count.run, (0, 60, 3600), turns=10)
        left.append(library.days_left())

    assert left == [*range(29, -1, -1), None]


def test_a_failure_is_logged_and_tried_an_hour_later(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks that the app keeps running, and that no detail is quoted."""
    runs: list[float] = []
    loop = controlled_time.Loop()

    def work(_: hourly.Stopping) -> None:
        runs.append(loop.now)
        if len(runs) == 1:
            raise errors.StorageError("disk I/O error")
        raise ValueError("Secret-name")

    _run_hours(loop, work, (0, 3600, 7200, 10800))

    assert runs == [3600, 7200, 10800]
    assert "Work failed: disk I/O error" in caplog.text
    assert "ValueError" in caplog.text
    assert "Secret-name" not in caplog.text


def test_work_that_runs_is_told_that_the_app_stops() -> None:
    """Checks that long work can leave the rest for later."""
    started = threading.Event()
    told: list[bool] = []
    loop = controlled_time.Loop()

    def work(stopping: hourly.Stopping) -> None:
        started.set()
        deadline = time.monotonic() + 5
        while not stopping() and time.monotonic() < deadline:
            time.sleep(0.001)
        told.append(stopping())

    async def scenario() -> None:
        async with hourly.Hourly(work, "Work failed"):
            await asyncio.sleep(0)
            loop.now = hourly.SECONDS
            await asyncio.to_thread(started.wait, 5)

    loop.run_until_complete(scenario())
    loop.close()

    assert told == [True]


def test_the_application_counts_every_hour(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that the started application removes what has had its days."""
    monkeypatch.setattr(hourly, "SECONDS", 0.01)
    clock = bins.Clock()
    application = apps.create(data_directory, clock)
    with testclient.TestClient(
        application, base_url="http://localhost"
    ) as client:
        identifier = stores.upload(client, _CONTENT).json()["id"]
        client.delete(f"/api/templates/{identifier}")
        for _ in range(31):
            # Read first: a count may run as soon as the date has changed.
            left = client.get("/api/recycle-bin").json()["templates"]
            clock.pass_days(1)
            deadline = time.monotonic() + 5
            while left and client.get("/api/recycle-bin").json() == {
                "templates": left
            }:
                assert time.monotonic() < deadline
                time.sleep(0.005)

        assert client.get("/api/recycle-bin").json() == {"templates": []}
        # The files go after the bin is empty, and a stopping app leaves them.
        deadline = time.monotonic() + 5
        while stores.leftovers(data_directory):
            assert time.monotonic() < deadline
            time.sleep(0.005)


def test_a_failed_clean_up_is_done_an_hour_later(
    library: _Bin,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks that the template goes, and its file at a later count."""
    for number in range(1, 31):
        library.day(number)

    def fails(folder: file_folder.FileFolder, sha256: str) -> None:
        del folder, sha256
        raise errors.StorageError("disk trouble")

    with monkeypatch.context() as patch:
        patch.setattr(file_folder.FileFolder, "remove", fails)
        with caplog.at_level(logging.WARNING):
            assert library.day(31) is None

    assert "disk trouble" in caplog.text
    assert stores.leftovers(library.directory) == {library.sha256}
    library.count.run()
    assert not stores.leftovers(library.directory)
