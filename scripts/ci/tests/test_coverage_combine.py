"""Exercise combining the backend's coverage from its shards."""

import json
import os
import pathlib
import shutil
import subprocess
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_SOURCE = """def sign(number):
    if number < 0:
        return -1
    return 1
"""


def _own_environment() -> dict[str, str]:
    """Leaves out what would send the data into the running tests' report.

    Returns:
        The environment without coverage settings.
    """
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("COVERAGE_")
    }


def _measure(backend: pathlib.Path, data: pathlib.Path, number: int) -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "coverage",
            "run",
            "-p",
            f"api/app/run_{number}.py",
        ],
        cwd=backend,
        env={**_own_environment(), "COVERAGE_FILE": str(data)},
        check=True,
    )
    (found,) = data.parent.glob(f"{data.name}.*")
    found.rename(data)


def test_combined_report(tmp_path: pathlib.Path) -> None:
    """The reports count what either shard ran."""
    app = tmp_path / "backend/api/app"
    app.mkdir(parents=True)
    shutil.copy(_ROOT / "backend/pyproject.toml", tmp_path / "backend")
    (app / "sign.py").write_text(_SOURCE)
    (tmp_path / "scripts/ci").mkdir(parents=True)
    script = shutil.copy2(
        _ROOT / "scripts/ci/combine-coverage.sh", tmp_path / "scripts/ci"
    )
    for shard, number in ((1, -1), (2, 1)):
        (app / f"run_{shard}.py").write_text(
            f"import sign\nsign.sign({number})\n"
        )
        (tmp_path / f"shards/{shard}").mkdir(parents=True)
        _measure(
            tmp_path / "backend",
            tmp_path / f"shards/{shard}/coverage.data",
            shard,
        )
    stub = tmp_path / "uv"
    stub.write_text(
        f'''#!/bin/sh
shift 3
exec "{sys.executable}" "$@"
'''
    )
    stub.chmod(0o700)

    subprocess.run(
        [str(script), "shards"],
        cwd=tmp_path,
        env={
            **_own_environment(),
            "PATH": os.pathsep.join([str(tmp_path), os.environ["PATH"]]),
        },
        check=True,
    )

    report = json.loads((tmp_path / "coverage/backend/totals.json").read_text())
    measured = report["files"]["api/app/sign.py"]["summary"]
    assert measured["missing_lines"] == 0
    assert measured["missing_branches"] == 0
    assert (tmp_path / "coverage/backend/html/index.html").stat().st_size
