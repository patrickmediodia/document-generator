"""Starts and removes the converter's containers and volumes."""

from collections.abc import Sequence
import json
import os
import subprocess
import time
import types
from typing import Self
import uuid

RUNTIME = os.environ.get("CONVERTER_RUNTIME", "docker")
"""The command that runs containers: docker or podman."""

TEST_IMAGE = "docgen-converter-test"
REAL_IMAGE = "docgen-converter-real"
FOLDER = "/run/converter"
# How a converter runs. The memory is beside them, because one test lowers it.
RUN_OPTIONS = (
    "--network=none",
    "--read-only",
    "--cap-drop=all",
    "--security-opt=no-new-privileges",
    "--pids-limit=64",
    "--cpus=2",
    "--tmpfs=/tmp:size=1g,mode=1777",
    "--restart=always",
)
MEMORY = "1g"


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


class Converter:
    """A running converter with its shared folder, removed afterwards."""

    def __init__(self, image: str = TEST_IMAGE, memory: str = MEMORY) -> None:
        """Chooses names that no other container or volume has."""
        self.name = f"docgen-converter-{uuid.uuid4().hex[:12]}"
        self._image = image
        self._memory = memory

    def __enter__(self) -> Self:
        """Creates the volume and starts the converter on it.

        Returns:
            The running converter.

        Raises:
            RuntimeError: It did not start.
        """
        output("volume", "create", self.name)
        try:
            output(
                "run",
                "--detach",
                f"--name={self.name}",
                f"--volume={self.name}:{FOLDER}:ro",
                *RUN_OPTIONS,
                f"--memory={self._memory}",
                f"--memory-swap={self._memory}",
                self._image,
            )
        except RuntimeError:
            self._remove()
            raise
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: types.TracebackType | None,
    ) -> None:
        """Removes the converter, the app's side and the volume."""
        self._remove()

    def _remove(self) -> None:
        run("rm", "--force", self.name, f"{self.name}-app")
        run("volume", "rm", "--force", self.name)

    def app(
        self, steps: Sequence[dict[str, object]], seconds: float = 180
    ) -> dict[str, object]:
        """Runs the app's side in a second container.

        Returns:
            Its report.

        Raises:
            RuntimeError: The app's side failed.
            TypeError: The report is not one.
        """
        done = run(
            "run",
            "--rm",
            "--interactive",
            "--network=none",
            f"--name={self.name}-app",
            f"--volume={self.name}:{FOLDER}",
            TEST_IMAGE,
            "python3",
            "/app_side.py",
            stdin=json.dumps(list(steps)).encode(),
            seconds=seconds,
        )
        if done.returncode != 0:
            raise RuntimeError(done.stderr.decode(errors="replace"))
        report: object = json.loads(done.stdout)
        if not isinstance(report, dict):
            raise TypeError(report)
        return report

    def results(
        self, steps: Sequence[dict[str, object]], seconds: float = 180
    ) -> list[dict[str, object]]:
        """Runs the app's side.

        Returns:
            What each step saw.

        Raises:
            TypeError: The report has no list of results.
        """
        results = self.app(steps, seconds)["results"]
        if not isinstance(results, list):
            raise TypeError(results)
        return results

    def logs(self) -> str:
        """Reads what the service wrote.

        Returns:
            Both of its outputs.
        """
        done = run("logs", self.name)
        return (done.stdout + done.stderr).decode(errors="replace")

    def restarts(self) -> int:
        """Counts how often the runtime started the converter again.

        Returns:
            The number of restarts.
        """
        return int(output("inspect", "--format={{.RestartCount}}", self.name))

    def inside(self, *command: str) -> str:
        """Runs a command beside the service, while it is idle.

        Returns:
            What the command wrote.
        """
        return output("exec", self.name, *command)

    def runs(self) -> bool:
        """Looks whether the converter runs, and is not about to start again.

        Returns:
            Whether it does.
        """
        status = output("inspect", "--format={{.State.Status}}", self.name)
        return status == "running"

    def holds(self, path: str) -> bool:
        """Looks for a file beside the service.

        Returns:
            Whether it is there.
        """
        return run("exec", self.name, "test", "-e", path).returncode == 0

    def set_processors(self, number: float) -> None:
        """Changes how much the converter may compute, also after a restart."""
        output("update", f"--cpus={number}", self.name)

    def stop(self) -> float:
        """Asks the converter to stop.

        Returns:
            The seconds it took.
        """
        started = time.monotonic()
        output("stop", "--time=10", self.name)
        return time.monotonic() - started
