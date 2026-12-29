"""Measure fresh Word processes without loading the app in their parent."""

import base64
import io
import os
import subprocess
import sys
import time
import zipfile


class _Measured(subprocess.Popen[bytes]):
    """Use Linux wait4 in CPython 3.14's wait loop for per-child peak RSS."""

    peak = 0

    def _try_wait(self, wait_flags: int) -> tuple[int, int]:
        pid, status, usage = os.wait4(self.pid, wait_flags)
        if pid:
            self.peak = usage.ru_maxrss
        return pid, status


def _measure(module: str, phase: str, data: bytes) -> tuple[bytes, int, int]:
    args = [sys.executable, "-B"]
    if phase == "startup":
        args.extend(
            [
                "-c",
                (
                    f"import time,sys; from app.word import {module} as op; "
                    "print(time.perf_counter_ns(),file=sys.stderr,flush=True); "
                    "op.main()"
                ),
            ]
        )
    else:
        args.extend(["-m", "app.word." + module])
    start = time.perf_counter_ns()
    with _Measured(
        args,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={},
    ) as child:
        try:
            output, err = child.communicate(data, timeout=20)
            end = time.perf_counter_ns()
        except subprocess.TimeoutExpired:
            child.kill()
            raise
        if child.returncode or not child.peak:
            raise RuntimeError("Cannot measure Word process")
        if phase == "startup":
            if not err.strip().isdigit():
                raise RuntimeError("Missing Word startup timestamp")
            end = int(err)
        return output, end - start, child.peak


def main() -> None:
    """Receive synthetic inputs and send only timing and memory readings.

    Raises:
        RuntimeError: The scan or filled document failed validation.
    """
    for line in sys.stdin.buffer:
        phase, _, expected, request = line.split()
        order = base64.b64decode(request)
        document = order.partition(b"\n")[2]
        scan, check, check_rss = _measure("check", phase.decode(), document)
        if scan != base64.b64decode(expected):
            raise RuntimeError("Unexpected Word scan")
        filled, fill, fill_rss = _measure("fill", phase.decode(), order)
        with zipfile.ZipFile(io.BytesIO(filled)) as package:
            if b"Marker" not in package.read("word/document.xml"):
                raise RuntimeError("Missing marker in filled document")
        print(check, fill, check_rss, fill_rss, flush=True)


if __name__ == "__main__":
    main()
