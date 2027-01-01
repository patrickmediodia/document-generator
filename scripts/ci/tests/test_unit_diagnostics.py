"""Check live diagnostics against an isolated distributed pytest run."""

import os
import pathlib
import re
import subprocess
import sys

import pytest


def _run(folder: pathlib.Path, *args: str) -> int:
    with (folder / "output").open("w", encoding="utf-8") as output:
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-p",
                "xdist.plugin",
                "-p",
                "unit_diagnostics",
                *args,
            ],
            cwd=folder,
            env={
                **os.environ,
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                "PYTHONPATH": str(pathlib.Path(__file__).resolve().parents[1]),
            },
            stdout=output,
            stderr=subprocess.STDOUT,
            timeout=30,
            check=False,
        ).returncode


def _records(output: pathlib.Path) -> list[str]:
    records = []
    for line in output.read_text(encoding="utf-8").splitlines():
        if "pytest-case" in line:
            match = re.fullmatch(
                r"pytest-case ([0-9]+ [a-z]+ [a-z]+) [0-9]+\.[0-9]{3}s", line
            )
            assert match is not None, "unexpected data in diagnostics"
            records.append(match[1])
    return sorted(records)


def test_parameter_replay(tmp_path: pathlib.Path) -> None:
    """Local collection identifies distinct pass and skip records."""
    (tmp_path / "test_cases.py").write_text(
        """
import pytest

@pytest.mark.parametrize("value", ["::warning::private", "##[error]hidden"])
def test_item(value):
    if value.startswith("#"):
        pytest.skip("private skip reason")
""",
        encoding="utf-8",
    )
    (tmp_path / "conftest.py").write_text(
        """
import pytest

@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport():
    report = yield
    durations = {"setup": 0.125, "call": 2.0, "teardown": 0.5}
    report.duration = durations[report.when]
    return report
""",
        encoding="utf-8",
    )
    assert _run(tmp_path, "--collect-only", "-q") == pytest.ExitCode.OK
    output = tmp_path / "output"
    assert output.read_text(encoding="utf-8").splitlines()[:2] == [
        "test_cases.py::test_item[::warning::private]",
        "test_cases.py::test_item[##[error]hidden]",
    ]
    assert _run(tmp_path, "-n2", "--dist=worksteal") == pytest.ExitCode.OK
    assert _records(output) == ["0 complete passed", "1 complete skipped"]
    assert output.read_text(encoding="utf-8").count(" 2.625s") == 2


@pytest.mark.parametrize("interrupt", [False, True])
def test_failure_phases(tmp_path: pathlib.Path, *, interrupt: bool) -> None:
    """Each failure is visible even before the last teardown arrives."""
    (tmp_path / "test_cases.py").write_text(
        """
import pathlib
import pytest

@pytest.fixture
def broken_setup():
    raise RuntimeError("::error::secret setup")

@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("##[error]secret teardown")

def test_setup(broken_setup):
    pass

def test_teardown(broken_teardown):
    pass

def test_call():
    print("::warning::secret output", pathlib.Path.cwd())
    raise RuntimeError("secret call")
""",
        encoding="utf-8",
    )
    if interrupt:
        (tmp_path / "conftest.py").write_text(
            """
import pathlib
import pytest

@pytest.hookimpl(wrapper=True)
def pytest_runtest_logreport(report):
    yield
    if getattr(report, "item_index", None) == 2 and report.when == "call":
        data = pathlib.Path("output").read_bytes()
        pathlib.Path("snapshot").write_bytes(data)
        raise KeyboardInterrupt
""",
            encoding="utf-8",
        )
    code = _run(tmp_path, "-n1", "--dist=worksteal")
    expected = [
        "0 complete failed",
        "0 setup failed",
        "1 complete failed",
        "1 teardown failed",
        "2 call failed",
    ]
    if interrupt:
        assert code == pytest.ExitCode.INTERRUPTED
        assert _records(tmp_path / "snapshot") == expected
    else:
        assert code == pytest.ExitCode.TESTS_FAILED
        assert _records(tmp_path / "output") == [*expected, "2 complete failed"]


@pytest.mark.parametrize("field", ["item_index", "when", "outcome", "duration"])
def test_invalid_report(tmp_path: pathlib.Path, field: str) -> None:
    """Reject mismatched collection indexes or unsafe fields before output."""
    (tmp_path / "test_cases.py").write_text(
        "def test_first(): pass\ndef test_second(): pass\n", encoding="utf-8"
    )
    (tmp_path / "conftest.py").write_text(
        f"""
import pytest

@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logreport(report):
    if hasattr(report, "item_index"):
        values = {{
            "item_index": 1,
            "when": "::error::private",
            "outcome": "##[error]private",
            "duration": float("inf"),
        }}
        report.{field} = values[{field!r}]
""",
        encoding="utf-8",
    )
    assert _run(tmp_path, "-n1") == pytest.ExitCode.TESTS_FAILED
    assert not _records(tmp_path / "output")
