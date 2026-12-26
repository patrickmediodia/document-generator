"""Tests that a program which works on a document can make few system calls."""

from collections.abc import Iterator
import json
import pathlib
import platform
import signal
import socket
import stat
import subprocess
import sys

import apps
import attacks
import documents
from fastapi import testclient
import pytest

from app.web import dependencies
from app.word.isolation import system_calls

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux only")

ATTACKS = pathlib.Path(attacks.__file__)
PROBES = pathlib.Path(__file__).resolve().parents[2] / "helpers/word/probes.py"
GOOD = documents.docx(documents.paragraph("{{name}}"))
# Long enough that a loaded computer still starts a process in time.
SECONDS = 30.0


class _Victim:
    """A file, a listening port and a process, all made for one test."""

    def __init__(
        self,
        path: pathlib.Path,
        port: int,
        process: subprocess.Popen[str],
        address: int,
    ) -> None:
        self.path = path
        self.process = process
        self.target = attacks.Target(str(path), port, process.pid, address)

    def assert_untouched(self) -> None:
        """Checks that the file and the process are as they were made."""
        assert [each.name for each in self.path.parent.iterdir()] == ["library"]
        assert self.path.read_bytes() == b"templates"
        assert stat.S_IMODE(self.path.stat().st_mode) == 0o600
        assert self.process.poll() is None


@pytest.fixture(name="victim")
def _victim(tmp_path: pathlib.Path) -> Iterator[_Victim]:
    folder = tmp_path / "victim"
    folder.mkdir()
    path = folder / "library"
    path.write_bytes(b"templates")
    path.chmod(0o600)
    with (
        socket.create_server(("127.0.0.1", 0)) as server,
        subprocess.Popen(
            (sys.executable, "-B", str(ATTACKS), "victim"),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as process,
    ):
        assert process.stdout is not None
        address = int(process.stdout.readline())
        # Leaving the block closes its input, which ends it.
        yield _Victim(path, server.getsockname()[1], process, address)


def _attack(protection: str, name: str, target: attacks.Target) -> object:
    finished = subprocess.run(
        (sys.executable, "-B", str(ATTACKS), protection),
        input=json.dumps([name, *target]).encode(),
        capture_output=True,
        check=True,
        timeout=SECONDS,
    )
    answer: object = json.loads(finished.stdout)
    assert isinstance(answer, dict)
    return answer.get("outcome", answer.get("message"))


@pytest.mark.parametrize("name", attacks.ATTACKS)
def test_the_attack_works_without_protection(
    name: str, victim: _Victim
) -> None:
    """Checks that each attack is real, so that refusing it means something."""
    assert _attack("unprotected", name, victim.target) == "allowed"


@pytest.mark.parametrize("protection", ["filtered", "checking"])
@pytest.mark.parametrize("name", attacks.ATTACKS)
def test_refuses_the_attack(
    protection: str, name: str, victim: _Victim
) -> None:
    """Checks the filter by itself, and inside the real checking program."""
    assert _attack(protection, name, victim.target) == "EPERM"
    victim.assert_untouched()


def _run_probe(name: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        (sys.executable, "-B", str(PROBES), name),
        input=GOOD,
        capture_output=True,
        check=False,
        timeout=SECONDS,
    )


def test_the_filter_is_on_before_the_document_is_read() -> None:
    """Checks the order of the real program's steps."""
    answer: object = json.loads(_run_probe("on-when-read").stdout)

    assert isinstance(answer, dict)
    assert answer["message"] == "allowed"


def test_reads_no_document_if_the_filter_is_not_on() -> None:
    """Checks that the program confirms the filter itself."""
    finished = _run_probe("no-filter")

    assert finished.returncode == 3
    assert finished.stdout == b""


def test_sees_that_no_filter_is_on() -> None:
    """Checks the confirmation in a process that has no filter of ours."""
    with pytest.raises(OSError, match="not on"):
        system_calls.require_on()


@pytest.mark.parametrize("probe", ["no-filter", "crash"])
def test_the_app_does_not_start_without_a_working_filter(
    probe: str, data_directory: pathlib.Path
) -> None:
    """Checks a filter that is not on, and a check that fails under it."""
    application = apps.create(data_directory)
    application.dependency_overrides[dependencies.get_check_command] = lambda: (
        (sys.executable, "-B", str(PROBES), probe)
    )

    client = testclient.TestClient(application)

    with pytest.raises(RuntimeError, match="sample"), client:
        pass


@pytest.mark.parametrize(
    ("machine", "largest"), [("riscv64", sys.maxsize), ("aarch64", 2**31 - 1)]
)
def test_the_app_says_which_processor_it_cannot_use(
    machine: str,
    largest: int,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks an unknown processor, and a 32-bit Python on a known one."""
    monkeypatch.setattr(platform, "machine", lambda: machine)
    monkeypatch.setattr(sys, "maxsize", largest)
    client = testclient.TestClient(apps.create(data_directory))

    with pytest.raises(RuntimeError, match=f"64-bit .*{machine}"), client:
        pass


def test_the_listed_calls_are_the_same_on_both_processors() -> None:
    """Checks the list, which is the approved one without the unneeded."""
    listed = {
        "read": (0, 63),
        "write": (1, 64),
        "brk": (12, 214),
        "mmap": (9, 222),
        "munmap": (11, 215),
        "clock_gettime": (228, 113),
        "exit_group": (231, 94),
    }
    intel = system_calls.PROCESSORS["x86_64"].calls
    arm = system_calls.PROCESSORS["aarch64"].calls

    assert {name: (intel[name], arm[name]) for name in intel} == listed
    assert arm.keys() == intel.keys()


def test_reading_the_clock_is_not_refused() -> None:
    """Checks the call that only some computers' clocks need."""
    finished = _run_probe("clock")
    answer: object = json.loads(finished.stdout)

    assert isinstance(answer, dict)
    assert answer["message"] == "allowed"


# An ARM computer cannot make a 32-bit call from a 64-bit program.
@pytest.mark.skipif(platform.machine() != "x86_64", reason="Intel only")
def test_ends_a_process_that_calls_as_another_processor_type() -> None:
    """Checks a 32-bit call, whose numbers the filter does not know."""
    # Without the filter the call answers, so refusing it means something.
    unfiltered = _run_probe("32-bit-call-unfiltered")
    if unfiltered.returncode == -signal.SIGSEGV:
        pytest.skip("This kernel runs without 32-bit calls")
    assert int(unfiltered.stdout) > 0

    finished = _run_probe("32-bit-call")

    assert finished.returncode == -signal.SIGSYS
    assert finished.stdout == b""


def test_does_not_report_a_refused_call_as_damage() -> None:
    """Checks a good document whose check opens a file under the filter."""
    finished = _run_probe("late-file")

    assert finished.stdout == b""
    assert b"PermissionError" in finished.stderr
