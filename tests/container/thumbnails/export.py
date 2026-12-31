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

_MIN_TWIPS = 2 * 1440
_MAX_TWIPS = 22 * 1440
_PAIR_SECONDS = 20
_PDF = "pdf:writer_pdf_Export"


def dimensions(width: object, height: object) -> tuple[int, int]:
    """Scales checked page dimensions before asking Writer for a bitmap.

    Returns:
        The two requested sizes. Writer adds one pixel to each.

    Raises:
        ValueError: The page exceeds the tested range.
    """
    if not (
        isinstance(width, int)
        and isinstance(height, int)
        and _MIN_TWIPS <= width <= _MAX_TWIPS
        and _MIN_TWIPS <= height <= _MAX_TWIPS
    ):
        raise ValueError("invalid page size")
    longest_side = max(width, height)
    max_pixels = 512
    return (
        round(width * max_pixels / longest_side) - 1,
        round(height * max_pixels / longest_side) - 1,
    )


def picture(width: int, height: int) -> str:
    """Builds a page-one request.

    Returns:
        The fixed Writer filter with bounded dimensions.
    """
    options = {"PageNumber": 1, "PixelWidth": width, "PixelHeight": height}
    params = {k: {"type": "long", "value": str(v)} for k, v in options.items()}
    return "png:writer_png_Export:" + json.dumps(params)


def _pause(process: int, fault: str) -> None:
    """Holds Writer for cancellation, a crash or the shared deadline."""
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
    """Returns Writer's exit code after reaping all converter children."""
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
    """Returns bounded PNG bytes or an empty result if Writer made none."""
    max_bytes = 128 * 1024
    path = conversion.WORK / "document.png"
    if not path.exists():
        return b""
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as file:
        failures.require(stat.S_ISREG(os.fstat(file.fileno()).st_mode), "type")
        data = file.read(max_bytes + 1)
        failures.require(len(data) <= max_bytes, "PNG over 128 KiB")
        return data


def _start_writer(document: bytes, spec: str) -> int:
    """Returns the idle Writer PID using the converter's usual setup."""
    # Only this probe changes the export filter on the service's command.
    args = list(conversion._prepare(document))  # pylint: disable=protected-access
    args[args.index(_PDF)] = spec
    process = conversion._start(tuple(args))  # pylint: disable=protected-access
    os.sched_setscheduler(process, os.SCHED_IDLE, os.sched_param(0))
    failures.require(
        os.sched_getscheduler(process) == os.SCHED_IDLE, "priority"
    )
    return process


def _report(
    spec: str, mode: str, status: int, elapsed: float, data: bytes
) -> None:
    """Logs timing and cumulative container peak memory off the data pipe."""
    peak = pathlib.Path("/sys/fs/cgroup/memory.peak").read_text(
        encoding="ascii"
    )
    print(
        spec[:3],
        mode,
        status,
        round(elapsed, 3),
        "peak_bytes",
        peak.strip(),
        len(data),
        hashlib.sha256(data).hexdigest(),
        file=sys.stderr,
    )


def _export(
    document: bytes,
    spec: str,
    deadline: float,
    mode: str,
    *,
    required: bool = True,
) -> bytes:
    """Returns the output after checking Writer exit, cleanup and timing.

    Only the PNG probe without Draw permits a failed normal exit.
    """
    start = time.monotonic()
    original = own_settings.read()
    process = _start_writer(document, spec)
    fault = mode in {"interrupt", "expiry", "crash"}
    if fault:
        _pause(process, mode)
    status = _wait(process, deadline, mode)
    data = b""
    if fault:
        failures.require(status == -signal.SIGKILL, "survived interruption")
    else:
        if required:
            failures.require(status == 0, "Writer failed")
        output = result.read(conversion.RESULT) if spec == _PDF else _png()
        data = output or b""
    leftovers.empty()
    failures.require(own_settings.read() == original, "changed settings")
    failures.require(not conversion.WORK.exists(), "retained work directory")
    end = time.monotonic()
    cleanup_grace = 2 if mode == "expiry" else 0
    failures.require(end < deadline + cleanup_grace, "late")
    _report(spec, mode, status, end - start, data)
    return data


def _faults(document: bytes, png: str) -> None:
    """Checks PDF recovery and PNG failures against one recovered PDF."""
    _export(document, _PDF, time.monotonic() + _PAIR_SECONDS, "interrupt")
    deadline = time.monotonic() + _PAIR_SECONDS
    pdf = _export(document, _PDF, deadline, "recovery")
    _export(document, png, deadline, "interrupt")
    _export(document, png, deadline, "crash")
    _export(document, png, deadline, "expiry")
    failures.require(time.monotonic() >= deadline, "deadline not exercised")
    failures.require(pdf.startswith(b"%PDF-"), "lost PDF")


def _check_invalid_sizes() -> None:
    """Rejects unsafe values on either axis before starting Writer."""
    for invalid in (
        0,
        1,
        -1,
        _MAX_TWIPS + 1,
        12000.5,
        float("inf"),
        float("nan"),
    ):
        for pair in ((invalid, 15840), (12240, invalid)):
            try:
                dimensions(*pair)
            except ValueError:
                continue
            failures.require(False, "unsafe page accepted")


def _measure(line: str, variant: str, run: str, *, first: bool) -> None:
    """Exports one blank and sends comparison pairs to standard output."""
    label, width, height, encoded = line.split()
    document = base64.b64decode(encoded, validate=True)
    pixel_width, pixel_height = dimensions(int(width), int(height))
    print(label, width, height, pixel_width, pixel_height, file=sys.stderr)
    spec = picture(pixel_width, pixel_height)
    if run == "sample" and first and variant == "draw":
        _faults(document, spec)
    mode = "normal" if run == "sample" and not first else run
    deadline = time.monotonic() + _PAIR_SECONDS
    pdf = _export(document, _PDF, deadline, mode)
    failures.require(pdf, "missing PDF")
    if run == "pdf":
        return
    expect_png = variant == "draw"
    png = _export(document, spec, deadline, mode, required=expect_png)
    failures.require(bool(png) == expect_png, "unexpected PNG")
    if run == "compare":
        print(
            label,
            pixel_width + 1,
            pixel_height + 1,
            base64.b64encode(pdf).decode(),
            base64.b64encode(png).decode(),
        )


def main() -> None:
    """Sends only the candidate pairs to the comparison container."""
    failures.require(os.getpid() == 1 and os.getuid() == 10001, "isolation")
    privacy.forbid_reading()
    variant, run = sys.argv[1:]
    _check_invalid_sizes()
    count = 0
    for count, line in enumerate(sys.stdin, 1):
        _measure(line, variant, run, first=count == 1)
    failures.require(count == 6, "incomplete blank set")


if __name__ == "__main__":
    main()
