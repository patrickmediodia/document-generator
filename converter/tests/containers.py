"""Starts and removes the converter's containers and volumes."""

from collections.abc import Sequence
import os
import subprocess

RUNTIME = os.environ.get("CONVERTER_RUNTIME", "docker")
"""The command that runs containers: docker or podman."""

TEST_IMAGE = "docgen-converter-test"
REAL_IMAGE = "docgen-converter-real"


def run(
    *arguments: str, stdin: bytes = b"", seconds: float = 120
) -> subprocess.CompletedProcess[bytes]:
    """Runs one command of the container runtime.

    Returns:
        The finished command with its output.
    """
    return subprocess.run(
        [RUNTIME, *arguments],
        input=stdin,
        capture_output=True,
        timeout=seconds,
        check=False,
    )


def output(*arguments: str, seconds: float = 120) -> str:
    """Runs one command of the container runtime, which must succeed.

    Returns:
        What it wrote to standard output.

    Raises:
        RuntimeError: The command failed.
    """
    done = run(*arguments, seconds=seconds)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.decode(errors="replace"))
    return done.stdout.decode(errors="replace").strip()


def run_once(
    image: str, command: Sequence[str]
) -> subprocess.CompletedProcess[bytes]:
    """Runs a command in a new container with no network, then removes it.

    Returns:
        The finished container with its output.
    """
    return run("run", "--rm", "--network=none", image, *command)
