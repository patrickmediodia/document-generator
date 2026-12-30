"""Exercise paired Word measurements without Docker or a timing dependency."""

import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
_COMMAND = ROOT / "tests/speed/word_startup.py"


def _run(
    folder: pathlib.Path, program: str
) -> subprocess.CompletedProcess[str]:
    docker = folder / "docker"
    docker.write_text(f"#!{sys.executable}\nimport sys\n" + program)
    docker.chmod(0o700)
    return subprocess.run(
        [
            sys.executable,
            str(_COMMAND),
            "sha256:" + "a" * 64,
            "1" * 40,
            "sha256:" + "b" * 64,
            "2" * 40,
        ],
        cwd=ROOT,
        env={
            **os.environ,
            "PATH": os.pathsep.join((str(folder), os.environ["PATH"])),
            "PYTHONPATH": "backend/api:tests/container",
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )


def test_pairs(tmp_path: pathlib.Path) -> None:
    """Alternate adjacent trials, rotating fixtures and excluding warm-up."""
    result = _run(
        tmp_path,
        """
import subprocess

for index, line in enumerate(sys.stdin):
    if index in (1, 91) and "sha256:" + "a" * 64 in sys.argv:
        subprocess.run(
            [sys.executable, *sys.argv[-3:]],
            input=line.encode(),
            cwd="backend/api",
            check=True,
        )
    else:
        print(10, 90, 40000, 41000, flush=True)
""",
    )
    assert result.returncode == 0, result.stderr
    rows = [
        row.split()
        for row in result.stdout.splitlines()
        if row.startswith("sample ")
    ]
    assert len(rows) == 362
    assert [row[1:5] for row in rows[:2]] == [
        ["warm", "0", "5/20", "baseline"],
        ["warm", "0", "5/20", "candidate"],
    ]
    for phase in ("wall", "startup"):
        samples = [row[2:5] for row in rows if row[1] == phase]
        for trial in range(30):
            for position, mix in enumerate(("1/1", "5/20", "20/200")):
                start = trial * 6 + (position - trial) % 3 * 2
                sides = ["baseline", "candidate"][:: (-1) ** trial]
                assert samples[start : start + 2] == [
                    [str(trial), mix, side] for side in sides
                ]


def test_summary(tmp_path: pathlib.Path) -> None:
    """Sum before aggregating and count ties against the candidate."""
    result = _run(
        tmp_path,
        """
candidate = "sha256:" + "b" * 64 in sys.argv
for index, line in enumerate(sys.stdin):
    trial = (index-1) // 3 % 30
    check = (trial+1) * 1000000
    total = (100 - int(candidate and trial < 23)) * 1000000
    print(check, total-check, 40000, 41000, flush=True)
""",
    )
    assert result.returncode == 0, result.stderr
    assert "wall 5/20 check_ms 15.5 29.0 15.5 29.0 0" in result.stdout
    assert "wall 5/20 combined_ms 100.0 100.0 99.0 100.0 23" in result.stdout
    assert "startup 1/1 combined_ms 100.0 100.0 99.0 100.0 23" in result.stdout
    assert "wall 20/200 fill_KiB 41000.0 41000 41000.0 41000 0" in result.stdout


def test_malformed_measurement(tmp_path: pathlib.Path) -> None:
    """Abort without echoing a worker's unexpected output."""
    result = _run(
        tmp_path,
        """
for line in sys.stdin:
    print("private payload", flush=True)
""",
    )
    assert result.returncode != 0
    assert "invalid Word measurement" in result.stderr
    assert "private payload" not in result.stdout + result.stderr
    assert "base_median" not in result.stdout
