"""Measures checking and filling with documents of growing size.

Each document gets a process of its own, as in the app. A row is right if its
numbers grow no faster than the document, or if it says which limit stopped it.
"""

from concurrent import futures
import dataclasses
import json
import os
import pathlib
import re
import subprocess
import sys
import time

import word_files

from app import errors
from app.processing import checking
from app.processing import uploads
from app.word import fill
from app.word import results
from app.word.filling import prepare

# It is gone once a process has ended.
_PEAK = re.compile(r"^VmHWM:\s+(\d+)", re.MULTILINE)
# The programs find the app here, as they have no environment.
_BACKEND = pathlib.Path(__file__).resolve().parents[2] / "backend" / "api"
# How many of its things the smallest document has. The next has twice as many.
_FIRST_COUNTS = {
    "pages of text": 25,
    "megabytes of pictures": 1,
    "ways to write a date": 250,
}
_USUAL_FIRST_COUNT = 12_500
_MOST_DOCUMENTS = 10


@dataclasses.dataclass(frozen=True)
class _Run:
    """What one process took, and what it wrote.

    The processor time leaves out most of what other programs cost.
    """

    output: bytes
    status: int
    seconds: float
    processor_seconds: float
    megabytes: float

    def __str__(self) -> str:
        return (
            f"{self.seconds:6.2f} s {self.processor_seconds:6.2f} s"
            f" {self.megabytes:5.0f} MB"
        )


def _most_memory(process: int) -> float:
    """Watches a process until it ends.

    The system also reports a peak at the end, but counts this program's own
    memory in it.

    Returns:
        The megabytes that it used at its peak.
    """
    status = pathlib.Path(f"/proc/{process}/status")
    kilobytes = 0
    while peak := _PEAK.search(status.read_text(encoding="utf-8")):
        kilobytes = int(peak[1])
        time.sleep(0.005)
    return kilobytes / 1024


def _run(command: tuple[str, ...], content: bytes) -> _Run:
    """Runs one of the app's document programs.

    Returns:
        What it took.
    """
    started = time.monotonic()
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        cwd=_BACKEND,
        env={},
    )
    assert process.stdin is not None
    assert process.stdout is not None
    with process.stdin, process.stdout, futures.ThreadPoolExecutor() as pool:
        memory = pool.submit(_most_memory, process.pid)
        # The program reads its whole input before it writes.
        process.stdin.write(content)
        process.stdin.close()
        output = process.stdout.read()
    _, status, used = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    return _Run(
        output=output,
        status=process.returncode,
        seconds=time.monotonic() - started,
        processor_seconds=used.ru_utime + used.ru_stime,
        megabytes=memory.result(),
    )


def _stopped_by(run: _Run) -> str:
    """Says which limit a run met.

    Returns:
        The limit, or an empty text for a run that did its work.
    """
    if run.seconds > checking.RUN_SECONDS:
        return f"stopped after {checking.RUN_SECONDS:.0f} s"
    if run.status != 0:
        return f"ended with status {run.status}"
    if run.output.startswith(b'{"code"'):
        return str(json.loads(run.output)["code"])
    return ""


def _answers(found: results.Accepted) -> dict[str, str | bool]:
    """Answers each field with what its kind takes.

    Returns:
        The answers, by field ID.
    """
    by_kind: dict[str, str | bool] = {
        "text": "Ada Lovelace",
        "date": "2027-01-04",
        "choice": "Leeds",
        "checkbox": True,
    }
    return {field.root.id: by_kind[field.root.type] for field in found.fields}


def _measure(content: bytes) -> tuple[str, str]:
    """Checks a document, then fills it.

    Returns:
        What both took, and which limit stopped them, if one did.
    """
    if len(content) > uploads.MAX_UPLOAD_BYTES:
        return "", "the app takes no file of this size"
    check = _run(checking.CHECK_COMMAND, content)
    stopped = _stopped_by(check)
    if stopped:
        return str(check), stopped
    found = results.Accepted.model_validate_json(check.output)
    try:
        written = prepare.make(found, _answers(found))
    except errors.RefusedError as refused:
        return str(check), refused.code
    filling = _run(checking.FILL_COMMAND, fill.request(content, written))
    return f"{check} | {filling}", _stopped_by(filling)


def _measure_growing(name: str) -> None:
    """Doubles a document until a limit stops it, and prints each size."""
    print(
        f"\n{name}\n     count     file | check: time, processor, memory | fill"
    )
    count = _FIRST_COUNTS.get(name, _USUAL_FIRST_COUNT)
    for _ in range(_MOST_DOCUMENTS):
        content = word_files.REPEATED[name](count)
        took, stopped = _measure(content)
        size = f"{len(content) / 1024:.0f} kB"
        print(f"{count:>10,} {size:>8} | {took} {stopped}", flush=True)
        if stopped:
            return
        count *= 2


def main() -> None:
    """Measures each kind of document named, or all of them."""
    for name in sys.argv[1:] or word_files.REPEATED:
        _measure_growing(name)


if __name__ == "__main__":
    main()
