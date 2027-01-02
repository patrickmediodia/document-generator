"""Exercise the unit command with stand-ins for both test runners."""

import os
import pathlib
import subprocess

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_PAGE = "frontend test -- --coverage --maxWorkers=4"
_BACKEND = (
    "-rs --numprocesses=4 --dist=worksteal --cov --cov-report=term "
    "--cov-report=html --cov-report=json api/tests "
    "../scripts/pylint_plugins/tests ../scripts/ci/tests"
)
_PYTEST = "run --locked python -m pytest"


def _run(
    folder: pathlib.Path, *args: str, failure: str = ""
) -> subprocess.CompletedProcess[str]:
    for runner in ("npm", "uv"):
        stub = folder / runner
        stub.write_text(
            """#!/bin/sh
set -eu
if [ "${6-}" = -p ]; then
  test -f "$PYTHONPATH/unit_diagnostics.py"
fi
echo "${PWD##*/} $*"
if [ "${0##*/}" = "$FAILURE" ]; then exit 17; fi
""",
            encoding="utf-8",
        )
        stub.chmod(0o700)
    return subprocess.run(
        [str(_ROOT / "scripts/test-unit.sh"), *args],
        cwd=folder,
        env={
            "PATH": os.pathsep.join([str(folder), os.environ["PATH"]]),
            "FAILURE": failure,
        },
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("args", "commands"),
    [
        (("page",), [f"{_ROOT.name} --prefix {_PAGE}"]),
        (("backend",), [f"backend {_PYTEST} -p unit_diagnostics {_BACKEND}"]),
        (
            (),
            [f"{_ROOT.name} --prefix {_PAGE}", f"backend {_PYTEST} {_BACKEND}"],
        ),
    ],
)
def test_unit_modes(
    tmp_path: pathlib.Path, args: tuple[str, ...], commands: list[str]
) -> None:
    """Each mode runs only the intended suites with coverage and workers."""
    result = _run(tmp_path, *args)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == commands


@pytest.mark.parametrize("part", ["1/2", "2/2"])
def test_backend_shard(tmp_path: pathlib.Path, part: str) -> None:
    """A shard runs the backend's suites, and lists which tests it ran."""
    result = _run(tmp_path, "backend", part)
    assert result.returncode == 0, result.stderr
    shard = (
        f"-p unit_diagnostics -p unit_shard --shard={part} "
        f"--shard-lists={_ROOT}/coverage/backend"
    )
    assert result.stdout.splitlines() == [
        f"backend {_PYTEST} {shard} {_BACKEND}"
    ]


@pytest.mark.parametrize(
    "args",
    [
        ("pages",),
        ("",),
        ("page", "backend"),
        ("page", "1/2"),
        ("backend", ""),
        ("backend", "3/2"),
        ("backend", "1/2", "2/2"),
    ],
)
def test_invalid_arguments(
    tmp_path: pathlib.Path, args: tuple[str, ...]
) -> None:
    """A misspelled mode must not run a different suite."""
    result = _run(tmp_path, *args)
    assert result.returncode != 0
    assert "Usage:" in result.stderr
    assert not result.stdout


@pytest.mark.parametrize(
    ("args", "failure"),
    [(("page",), "npm"), (("backend",), "uv"), ((), "npm"), ((), "uv")],
)
def test_failed_suite(
    tmp_path: pathlib.Path, args: tuple[str, ...], failure: str
) -> None:
    """The command exits at the first failing runner with its status."""
    result = _run(tmp_path, *args, failure=failure)
    assert result.returncode == 17
    if failure == "npm":
        assert "pytest" not in result.stdout
