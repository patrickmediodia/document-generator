"""Stream safe test results from the distributed pytest controller."""

from collections.abc import Sequence
import dataclasses
import math

import pytest


@dataclasses.dataclass
class _Case:
    outcome: str = "passed"
    duration: float = 0.0


def _emit(index: int, phase: str, outcome: str, duration: float) -> None:
    print(
        f"\npytest-case {index} {phase} {outcome} {duration:.3f}s", flush=True
    )


def _index(ids: Sequence[str], report: pytest.TestReport) -> int:
    index: object = getattr(report, "item_index", None)
    if (
        not isinstance(index, int)
        or isinstance(index, bool)
        or not 0 <= index < len(ids)
        or ids[index] != report.nodeid
    ):
        pytest.exit(
            "Test index does not match the collection",
            returncode=pytest.ExitCode.TESTS_FAILED,
        )
    return index


def _validate(report: pytest.TestReport) -> None:
    if (
        report.when not in ("setup", "call", "teardown")
        or report.outcome not in ("passed", "skipped", "failed")
        or not isinstance(report.duration, float)
        or not math.isfinite(report.duration)
        or report.duration < 0
    ):
        pytest.exit(
            "Invalid test phase, outcome or duration",
            returncode=pytest.ExitCode.TESTS_FAILED,
        )


class _Diagnostics:
    """Pair worker reports with a single collection for this session."""

    def __init__(self) -> None:
        self.ids: tuple[str, ...] | None = None
        self.running: dict[int, _Case] = {}

    def pytest_xdist_node_collection_finished(self, ids: Sequence[str]) -> None:
        """Remember the collection shared by the workers."""
        if self.ids is not None and self.ids != tuple(ids):
            pytest.exit(
                "Workers collected different tests",
                returncode=pytest.ExitCode.TESTS_FAILED,
            )
        self.ids = tuple(ids)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Accumulate elapsed time through teardown for each item."""
        index = _index(self.ids or (), report)
        _validate(report)
        case = self.running.setdefault(index, _Case())
        case.duration += report.duration
        if report.failed:
            case.outcome = "failed"
            _emit(index, report.when, "failed", report.duration)
        elif report.skipped and case.outcome != "failed":
            case.outcome = "skipped"
        if report.when == "teardown":
            self.running.pop(index)
            _emit(index, "complete", case.outcome, case.duration)


def pytest_sessionstart(session: pytest.Session) -> None:
    """Listen for reports only on the distributed controller."""
    manager = session.config.pluginmanager
    if manager.hasplugin("dsession"):
        manager.register(_Diagnostics())
