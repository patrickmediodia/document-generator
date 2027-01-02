"""Check that the two backend shards share out every test once."""

import os
import pathlib
import subprocess
import sys

import pytest

_SCRIPTS = pathlib.Path(__file__).resolve().parents[1]
_CASES = """
import pytest

@pytest.mark.parametrize("number", range(20))
def test_item(number):
    pass
"""


def _run_shard(folder: pathlib.Path, shard: str, *args: str) -> int:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "unit_shard",
            f"--shard={shard}",
            f"--shard-lists={folder}/lists/{shard[0]}",
            *args,
        ],
        cwd=folder,
        env={
            **os.environ,
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTHONPATH": str(_SCRIPTS),
        },
        capture_output=True,
        timeout=60,
        check=False,
    ).returncode


def _check(folder: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(_SCRIPTS / "check_unit_shards.py"),
            str(folder / "lists/1"),
            str(folder / "lists/2"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def _lines(path: pathlib.Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


@pytest.fixture(name="shards")
def _shards(tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "test_cases.py").write_text(_CASES, encoding="utf-8")
    for shard in ("1/2", "2/2"):
        assert _run_shard(tmp_path, shard) == 0
    return tmp_path


@pytest.mark.parametrize("workers", [(), ("-p", "xdist.plugin", "-n", "2")])
def test_every_test_once(
    tmp_path: pathlib.Path, workers: tuple[str, ...]
) -> None:
    """Each shard runs a part, and the parts make up the whole."""
    (tmp_path / "test_cases.py").write_text(_CASES, encoding="utf-8")
    for shard in ("1/2", "2/2"):
        assert _run_shard(tmp_path, shard, *workers) == 0
    first, second = (
        _lines(tmp_path / "lists" / part / "selected.txt") for part in "12"
    )
    assert first and second
    assert len(first + second) == len(set(first + second)) == 20
    assert _check(tmp_path).returncode == 0


def test_names_stay_private(shards: pathlib.Path) -> None:
    """The lists are uploaded, and names can include test data."""
    listed = (shards / "lists/1/collected.txt").read_text(encoding="utf-8")
    assert "test_item" not in listed


def test_in_neither(shards: pathlib.Path) -> None:
    """A test that no shard ran fails the check."""
    selected = shards / "lists/1/selected.txt"
    selected.write_text("".join(f"{line}\n" for line in _lines(selected)[1:]))
    result = _check(shards)
    assert result.returncode != 0
    assert "1 in neither" in result.stderr
    assert "Rerun all jobs" in result.stderr


def test_in_both(shards: pathlib.Path) -> None:
    """A test that both shards ran fails the check."""
    repeated = _lines(shards / "lists/2/selected.txt")[0]
    with (shards / "lists/1/selected.txt").open("a") as selected:
        selected.write(f"{repeated}\n")
    result = _check(shards)
    assert result.returncode != 0
    assert "1 run more than once" in result.stderr
    assert "Rerun all jobs" in result.stderr


def test_different_collections(shards: pathlib.Path) -> None:
    """Shards that saw different tests cannot be compared."""
    with (shards / "lists/2/collected.txt").open("a") as collected:
        collected.write("another\n")
    result = _check(shards)
    assert result.returncode != 0
    assert "different tests" in result.stderr
    assert "Rerun all jobs" in result.stderr


@pytest.mark.parametrize("name", ["collected.txt", "selected.txt"])
def test_missing_list(shards: pathlib.Path, name: str) -> None:
    """A shard without its lists fails the check."""
    (shards / "lists/2" / name).unlink()
    assert _check(shards).returncode != 0


def test_nothing_collected(shards: pathlib.Path) -> None:
    """Empty lists prove nothing."""
    for path in (shards / "lists").rglob("*.txt"):
        path.write_text("")
    assert _check(shards).returncode != 0


@pytest.mark.parametrize("shard", ["0/2", "3/2", "2", "a/b"])
def test_invalid_shard(tmp_path: pathlib.Path, shard: str) -> None:
    """A misspelled shard runs nothing."""
    (tmp_path / "test_cases.py").write_text(_CASES, encoding="utf-8")
    assert _run_shard(tmp_path, shard) == pytest.ExitCode.USAGE_ERROR
