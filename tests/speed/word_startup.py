"""Compare two application images with fresh Word processes.

Run tests/speed/measure.sh word_startup BASE_ID BASE_REV NEW_ID NEW_REV
on a quiet Linux host with cgroup v2. Give immutable sha256: image IDs and
full Git revisions. Keep stdout for each run in a separate file.
"""

import argparse
import base64
import contextlib
import pathlib
import re
import shutil
import subprocess
import time

from container_checks import documents
import word_pairs

from app.word import check
from app.word import fill
from app.word import results
from app.word.filling import prepare


def _fixture(pages: int, fields: int) -> str:
    def paragraph(text: str) -> str:
        return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'

    body = []
    for number in range(fields):
        if number % (fields // pages) == 0:
            if number:
                body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            body.append(paragraph("LeaseProbe0"))
        body.append(paragraph(f"Tenant {number}: {{{{tenant{number}}}}}"))
        body.append(paragraph("Rent falls due on the first day of each month."))
    document = documents.docx("".join(body))
    scan = check.examine(document)
    if not isinstance(scan, results.Accepted) or len(scan.fields) != fields:
        raise ValueError("Unexpected Word fixture scan")
    order = prepare.make(scan, {scan.fields[0].root.id: "Marker"}, for_pdf=True)
    expected = base64.b64encode(scan.model_dump_json().encode())
    request = base64.b64encode(fill.request(document, order))
    return f"{expected.decode()} {request.decode()}"


def _worker(image: str) -> subprocess.Popen[str]:
    docker = shutil.which("docker")
    if not docker:
        raise RuntimeError("Install Docker to run the comparison")
    program = (
        pathlib.Path(__file__)
        .with_name("word_probe.py")
        .read_text(encoding="utf-8")
    )
    return subprocess.Popen(
        [
            docker,
            "run",
            "-i",
            "--rm",
            "--pull=never",
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--memory=5g",
            "--memory-swap=5g",
            "--pids-limit=128",
            image,
            "python",
            "-B",
            "-c",
            program,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )


def _sample(worker: subprocess.Popen[str], request: str) -> list[int]:
    assert worker.stdin and worker.stdout
    print(request, file=worker.stdin, flush=True)
    values = worker.stdout.readline().split()
    if len(values) != 4 or not all(
        v.isdecimal() and int(v) > 0 for v in values
    ):
        raise ValueError("Missing or invalid Word measurement")
    return [int(value) for value in values]


def _cpu() -> dict[str, int]:
    rows = (
        pathlib.Path("/sys/fs/cgroup/cpu.stat")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    return {name: int(value) for name, value in (row.split() for row in rows)}


def _run(
    workers: dict[str, subprocess.Popen[str]], inputs: dict[str, str]
) -> None:
    mixes = list(inputs)
    quota = pathlib.Path("/sys/fs/cgroup/cpu.max")
    print(
        "cpu.max",
        quota.read_text(encoding="utf-8").strip()
        if quota.exists()
        else "unknown",
    )
    print(
        "columns: sample phase trial pages/fields side "
        "check_ns fill_ns check_KiB fill_KiB"
    )
    for phase in ("warm", "wall", "startup"):
        before = _cpu()
        started = time.monotonic()
        series: dict[tuple[str, str], word_pairs.Series] = {}
        for trial in range(1 if phase == "warm" else 30):
            offset = trial % len(mixes)
            order = mixes[offset:] + mixes[:offset]
            for mix in ["5/20"] if phase == "warm" else order:
                sides = list(workers)
                if trial % 2:
                    sides.reverse()
                for side in sides:
                    values = _sample(
                        workers[side], f"{phase} {mix} {inputs[mix]}"
                    )
                    word_pairs.record(
                        series.setdefault((mix, side), {}), values
                    )
                    print(
                        "sample", phase, trial, mix, side, *values, flush=True
                    )

        delta = {k: v - before[k] for k, v in _cpu().items()}
        print(phase, "seconds", time.monotonic() - started, delta, flush=True)
        if phase != "warm":
            print(
                "phase mix metric base_median base_p95 new_median new_p95 wins"
            )
            for mix in mixes:
                word_pairs.report(
                    f"{phase} {mix}",
                    series[mix, "baseline"],
                    series[mix, "candidate"],
                )


def main() -> None:
    """Run the comparison.

    Raises:
        RuntimeError: A measurement container failed.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("base_revision")
    parser.add_argument("candidate")
    parser.add_argument("new_revision")
    args = parser.parse_args()
    images = {"baseline": args.baseline, "candidate": args.candidate}
    revisions = [args.base_revision, args.new_revision]
    if not all(re.fullmatch("sha256:[a-f0-9]{64}", i) for i in images.values()):
        parser.error("Supply full sha256: image IDs")
    if not all(re.fullmatch("[a-f0-9]{40}", rev) for rev in revisions):
        parser.error("Supply full Git revisions")
    inputs = {
        f"{p}/{f}": _fixture(p, f) for p, f in ((1, 1), (5, 20), (20, 200))
    }
    with contextlib.ExitStack() as stack:
        workers = {}
        for (side, image), revision in zip(
            images.items(), revisions, strict=True
        ):
            print(side, image, revision)
            workers[side] = stack.enter_context(_worker(image))
        _run(workers, inputs)
    for worker in workers.values():
        if worker.returncode:
            raise RuntimeError("Measurement container failed")


if __name__ == "__main__":
    main()
