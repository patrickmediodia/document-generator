"""Runs the preview capacity baseline in its own disposable Compose project."""

import argparse
import pathlib
import shutil
import subprocess
import tempfile
import time

from container_checks import stack

_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _converter_ids(app: stack.Stack) -> set[int]:
    """Reads the host process numbers of the four converter services.

    Returns:
        The processes that start LibreOffice.

    Raises:
        RuntimeError: A converter is missing.
    """
    ids: set[int] = set()
    for index in range(1, 5):
        state = app.inspect(f"converter-{index}").get("State")
        match state:
            case {"Pid": int(pid)} if pid > 0:
                ids.add(pid)
            case _:
                raise RuntimeError("A converter is missing")
    if len(ids) != 4:
        raise RuntimeError("Expected four separate converters")
    return ids


def _sample(driver: int, converters: set[int]) -> tuple[int, int]:
    """Reads only process numbers and resident memory from Linux.

    Returns:
        The browser tree's resident KiB and active converter count.

    Raises:
        RuntimeError: A converter has stopped or is outside the host.
    """
    rows = subprocess.check_output(
        ["/usr/bin/ps", "-e", "-o", "ppid=,pid=,rss="], text=True
    )
    children: dict[int, list[int]] = {}
    memory: dict[int, int] = {}
    for row in rows.splitlines():
        parent, pid, kib = map(int, row.split())
        memory[pid] = kib
        children.setdefault(parent, []).append(pid)
    if not converters.issubset(memory):
        raise RuntimeError("Expected four local converters")
    pending = children.get(driver, []).copy()
    total = 0
    while pending:
        child = pending.pop()
        total += memory[child]
        pending.extend(children.get(child, []))
    return total, len(converters.intersection(children))


def measure(app: stack.Stack, mode: str) -> None:
    """Runs the baseline against a newly started test stack.

    Raises:
        RuntimeError: A tool is missing or a run fails.
    """
    node = shutil.which("node")
    if not node or not shutil.which("pdftotext"):
        raise RuntimeError("Install Node.js and Poppler utilities")
    converters = _converter_ids(app)
    script = _ROOT / "tests/e2e/speed/capacity.ts"
    for count in ("20", "50"):
        for mix in ("distinct", "shared"):
            command = [node, str(script), str(app.port), mode, count, mix]
            peak = 0
            busy: list[int] = []
            with subprocess.Popen(command) as driver:
                while driver.poll() is None:
                    rss, active = _sample(driver.pid, converters)
                    peak = max(peak, rss)
                    busy.append(active)
                    time.sleep(0.1)
            if not busy:
                raise RuntimeError("No process samples")
            print(
                f"Chromium peak {peak / 1024:.0f} MiB RSS, active converters "
                f"mean {sum(busy) / len(busy):.2f}, max {max(busy)}",
                flush=True,
            )
            if driver.returncode:
                raise RuntimeError(f"{count} {mix} stopped")


def main() -> None:
    """Builds, measures and removes one throwaway installation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnostic", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="capacity-") as scratch:
        app = stack.Stack(
            "docgen-preview-capacity", 18690, _ROOT, pathlib.Path(scratch)
        )
        app.require_unused()
        try:
            app.start()
            measure(app, "diagnostic" if args.diagnostic else "baseline")
        finally:
            app.remove()


if __name__ == "__main__":
    main()
