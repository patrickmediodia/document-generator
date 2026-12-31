"""Measures and interrupts real Writer exports inside a disposable converter."""

import base64
import hashlib
import json
import os
import pathlib
import signal
import socket
import stat
import sys
import time

from container_checks import failures
from converter_service import conversion
from converter_service import ending
from converter_service import leftovers
from converter_service import messages
from converter_service import own_settings
from converter_service import privacy
from converter_service import result

_PDF = "pdf:writer_pdf_Export"


def dimensions(width: object, height: object) -> tuple[int, int]:
    """Scale checked page dimensions before asking Writer for a bitmap.

    Returns:
        The two requested sizes. Writer adds one pixel to each.

    Raises:
        ValueError: The page exceeds the tested range.
    """
    if not (
        isinstance(width, int)
        and isinstance(height, int)
        and 2880 <= width <= 31680
        and 2880 <= height <= 31680
    ):
        raise ValueError("invalid page size")
    extent = max(width, height)
    return round(width * 512 / extent) - 1, round(height * 512 / extent) - 1


def picture(x: int, y: int) -> str:
    """Build a page-one request.

    Returns:
        The fixed Writer filter with bounded dimensions.
    """
    options = {"PageNumber": 1, "PixelWidth": x, "PixelHeight": y}
    params = {k: {"type": "long", "value": str(v)} for k, v in options.items()}
    return "png:writer_png_Export:" + json.dumps(params)


def _pause(process: int, fault: str) -> None:
    os.kill(process, signal.SIGSTOP)
    stopped = os.waitid(
        os.P_PID, process, os.WSTOPPED | os.WEXITED | os.WNOWAIT
    )
    failures.require(stopped and stopped.si_code == os.CLD_STOPPED, "not held")
    if fault == "interrupt":
        client, server = socket.socketpair()
        with client, server:
            client.sendall(b"stop\n")
            failures.require(messages.has_spoken(server), "missed stop")
            messages.expect_stop(server)
    elif fault == "crash":
        os.kill(process, signal.SIGKILL)


def _wait(process: int, deadline: float, mode: str) -> int:
    maps = pathlib.Path(f"/proc/{process}/maps")
    loaded: set[str] = set()
    while mode != "interrupt" and time.monotonic() < deadline:
        if os.waitid(os.P_PID, process, os.WEXITED | os.WNOWAIT | os.WNOHANG):
            break
        if mode == "sample":
            loaded.update(
                line.split()[-1]
                for line in maps.read_text(encoding="utf-8").splitlines()
                if ".so" in line
            )
        time.sleep(0.01)
    status = ending.end_all_others()[process]
    if mode == "sample":
        failures.require(loaded, "no library samples")
        print("sampled", *sorted(loaded), file=sys.stderr)
    return os.waitstatus_to_exitcode(status)


def _png() -> bytes:
    path = conversion.WORK / "document.png"
    if not path.exists():
        return b""
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as file:
        failures.require(stat.S_ISREG(os.fstat(file.fileno()).st_mode), "type")
        data = file.read(131073)
        failures.require(len(data) <= 131072, "PNG over 128 KiB")
        return data


def _export(document: bytes, spec: str, deadline: float, mode: str) -> bytes:
    start = time.monotonic()
    original = own_settings.read()
    # Only this probe changes the export filter on the service's command.
    args = list(conversion._prepare(document))  # pylint: disable=protected-access
    args[args.index(_PDF)] = spec
    process = conversion._start(tuple(args))  # pylint: disable=protected-access
    os.sched_setscheduler(process, os.SCHED_IDLE, os.sched_param(0))
    failures.require(
        os.sched_getscheduler(process) == os.SCHED_IDLE, "priority"
    )
    fault = mode in {"interrupt", "expiry", "crash"}
    if fault:
        _pause(process, mode)
    status = _wait(process, deadline, mode)
    data = b""
    if fault:
        failures.require(status == -signal.SIGKILL, "survived interruption")
    else:
        if spec == _PDF or sys.argv[1] == "draw":
            failures.require(status == 0, "Writer failed")
        data = (
            (result.read(conversion.RESULT) or b"") if spec == _PDF else _png()
        )
    leftovers.empty()
    failures.require(own_settings.read() == original, "changed settings")
    failures.require(not conversion.WORK.exists(), "retained work directory")
    end = time.monotonic()
    failures.require(end < deadline + (2 if mode == "expiry" else 0), "late")
    peak = pathlib.Path("/sys/fs/cgroup/memory.peak").read_text(
        encoding="ascii"
    )
    print(
        spec[:3],
        mode,
        status,
        round(end - start, 3),
        "peak_bytes",
        peak.strip(),
        len(data),
        hashlib.sha256(data).hexdigest(),
        file=sys.stderr,
    )
    return data


def _faults(document: bytes, png: str) -> None:
    _export(document, _PDF, time.monotonic() + 20, "interrupt")
    deadline = time.monotonic() + 20
    pdf = _export(document, _PDF, deadline, "recovery")
    _export(document, png, deadline, "interrupt")
    _export(document, png, deadline, "crash")
    _export(document, png, deadline, "expiry")
    failures.require(time.monotonic() >= deadline, "deadline not exercised")
    failures.require(pdf.startswith(b"%PDF-"), "lost PDF")


def main() -> None:
    """Send only the candidate pairs to the comparison container."""
    failures.require(os.getpid() == 1 and os.getuid() == 10001, "isolation")
    privacy.forbid_reading()
    variant, run = sys.argv[1:]
    for invalid in (0, 1, -1, 31681, 12000.5, float("inf"), float("nan")):
        for pair in ((invalid, 15840), (12240, invalid)):
            try:
                dimensions(*pair)
            except ValueError:
                continue
            failures.require(False, "unsafe page accepted")
    count = 0
    for count, line in enumerate(sys.stdin, 1):
        label, width, height, encoded = line.split()
        document = base64.b64decode(encoded, validate=True)
        x, y = dimensions(int(width), int(height))
        print(label, width, height, x, y, file=sys.stderr)
        spec = picture(x, y)
        if run == "sample" and count == 1 and variant == "draw":
            _faults(document, spec)
        mode = "normal" if run == "sample" and count > 1 else run
        deadline = time.monotonic() + 20
        pdf = _export(document, _PDF, deadline, mode)
        failures.require(pdf, "missing PDF")
        if run == "pdf":
            continue
        png = _export(document, spec, deadline, mode)
        failures.require(bool(png) == (variant == "draw"), "unexpected PNG")
        if run == "compare":
            print(
                label,
                x + 1,
                y + 1,
                base64.b64encode(pdf).decode(),
                base64.b64encode(png).decode(),
            )
    failures.require(count == 6, "incomplete blank set")


if __name__ == "__main__":
    main()
