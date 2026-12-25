"""Tests that a download which hangs is stopped and tried again."""

import os
import pathlib
import subprocess

_SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "download.sh"


def _download(
    tmp_path: pathlib.Path, script: str
) -> tuple[subprocess.CompletedProcess[str], int]:
    """Runs a stand-in for a download, with one second for each attempt.

    Returns:
        The finished run and how often the download was started.
    """
    attempts = tmp_path / "attempts"
    command = f"echo >>{attempts}\n{script}"
    result = subprocess.run(
        [str(_SCRIPT), "the browsers", "sh", "-c", command],
        env={**os.environ, "DOWNLOAD_SECONDS": "1"},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    return result, len(attempts.read_text().splitlines())


def test_a_download_that_keeps_hanging_fails_and_is_named(
    tmp_path: pathlib.Path,
) -> None:
    """Checks the three attempts and the reason given at the end."""
    result, attempts = _download(tmp_path, "sleep 20")

    assert result.returncode == 1
    assert attempts == 3
    assert "::error::Could not download the browsers" in result.stdout


def test_a_second_attempt_can_succeed(tmp_path: pathlib.Path) -> None:
    """Checks that one hang does not fail the job."""
    mark = tmp_path / "hung"

    result, attempts = _download(
        tmp_path, f"test -f {mark} && exit 0\ntouch {mark}\nsleep 20"
    )

    assert result.returncode == 0
    assert attempts == 2
    assert "::warning::" in result.stdout
