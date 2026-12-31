"""Compares app and converter capacity on the same disposable Compose stack."""

import json
import os
import pathlib
import re
import statistics
from unittest import mock

from container_checks import failures
from container_checks import mixed_load
from container_checks import stack

_INSIDE = pathlib.Path(__file__).parent / "inside"


def _instrumented(app: stack.Stack) -> pathlib.Path:
    """Keeps the image's Uvicorn arguments while timing work in the test app.

    Returns:
        A Compose override for this test alone.

    Raises:
        failures.CheckError: The image no longer starts Uvicorn directly.
    """
    config = app.inspect().get("Config")
    match config:
        case {"Cmd": ["uvicorn", *args]}:
            command = [
                "python",
                "-c",
                (_INSIDE / "time_work.py").read_text(),
                *args,
            ]
        case _:
            raise failures.CheckError("expected the app to start Uvicorn")
    override = app.scratch / "timed.yaml"
    override.write_text(json.dumps({"services": {"app": {"command": command}}}))
    return override


def _limits(service: str, output: str, gib: int) -> None:
    values = dict(row.split() for row in output.splitlines())
    print(service, *output.splitlines(), flush=True)
    memory = gib * 1024**3
    expected = {
        "memory.max": memory,
        "memory.swap.max": 0,
        "pids.max": 128 if service == "app" else 64,
        "oom_kill": 0,
        "pid_denials": 0,
    }
    for key, value in expected.items():
        failures.require(
            values.get(key) == str(value), f"{service} needs {key}={value}"
        )
    if service == "app":
        failures.require(
            int(values["memory.peak"]) <= 0.8 * memory,
            "app exceeded 80% memory",
        )


def _resources(app: stack.Stack, gib: int) -> None:
    for service in (
        "app",
        "converter-1",
        "converter-2",
        "converter-3",
        "converter-4",
    ):
        output = app.compose(
            "exec",
            "-T",
            service,
            "python",
            "-",
            stdin=(_INSIDE / "cgroup.py").read_text(),
        ).stdout
        _limits(service, output, gib if service == "app" else 1)
        failures.require(
            app.inspect(service).get("RestartCount") == 0,
            f"{service} restarted",
        )


def _timings(logs: str, fills: int) -> None:
    measurements: dict[str, list[float]] = {}
    peak: dict[str, int] = {}
    for stage, depth, seconds in re.findall(
        r"measurement (\w+) (\d+) ([\d.e+-]+)", logs
    ):
        measurements.setdefault(stage, []).append(float(seconds))
        peak[stage] = max(peak.get(stage, 0), int(depth))
    for stage, values in sorted(measurements.items()):
        print(
            f"{stage} count={len(values)} peak_in_flight={peak[stage]} "
            f"median_s={statistics.median(values):.4f} max_s={max(values):.4f}"
        )
    timeouts = logs.count("was stopped at its time limit")
    print(f"worker_timeouts={timeouts}", flush=True)
    failures.require(not timeouts, "a document worker timed out")
    failures.require(
        len(measurements.get("fill", [])) == 12, "expected twelve fills"
    )
    failures.require(peak["fill"] <= fills, "too many active fills")
    failures.require(
        len(measurements.get("converter_wait", [])) >= 4, "missing PDF timings"
    )


def check(app: stack.Stack) -> None:
    """Exercises both memory budgets with normal and slow readers."""
    override = _instrumented(app)
    for gib, fills in ((5, 4), (10, 10)):
        for slots in (1, 2, 4):
            settings = {
                "DOCGEN_APP_MEMORY_GIB": str(gib),
                "DOCGEN_ACTIVE_FILLS": str(fills),
                "DOCGEN_BLANK_PDF_TRANSFERS": str(slots),
            }
            print(f"capacity GiB={gib} fills={fills} slots={slots}", flush=True)
            app.compose("down", "--volumes")
            with mock.patch.dict(os.environ, settings):
                app.compose(
                    "up",
                    "--no-build",
                    "--pull",
                    "never",
                    "--detach",
                    "--wait",
                    override=override,
                )
            failures.require(
                f"capacity settings {gib} {fills} {slots}" in app.logs(),
                "the app read different capacity settings",
            )
            try:
                forms = [
                    mixed_load.prepare(app.port, name)
                    for name in ("First", "Second")
                ]
                for pause in (0, 0.04):
                    print(f"read_pause_s_per_KiB={pause}", flush=True)
                    before = len(app.logs())
                    mixed_load.burst(app.port, forms, pause)
                    _timings(app.logs()[before:], fills)
            finally:
                _resources(app, gib)
