"""Runs Compose and the container runtime for the test project.

Both are reached through the `docker` command. To test on Podman, set
DOCKER_HOST to its socket.
"""

import json
import os
import pathlib
import subprocess
import sys

from container_checks import failures

# The project that people run, whose data a test must never touch.
OWN_PROJECT = "documents-generator"
_INSIDE = pathlib.Path(__file__).resolve().parent / "inside"
# Where a version keeps its Compose file: the first of these that it has.
COMPOSE_FILES = ("docker/compose.yaml", "compose.yaml")


def compose_file(folder: pathlib.Path) -> pathlib.Path:
    """Finds the Compose file of the version in a folder.

    Returns:
        The file.

    Raises:
        failures.CheckError: The folder has none.
    """
    for name in COMPOSE_FILES:
        if (folder / name).is_file():
            return folder / name
    raise failures.CheckError(f"{folder} has no Compose file")


class Stack:
    """One Compose project, on a port of its own."""

    def __init__(
        self,
        project: str,
        port: int,
        source: pathlib.Path,
        scratch: pathlib.Path,
    ) -> None:
        """Sets what is tested.

        Args:
            project: The Compose project's name.
            port: The port on this computer that the app answers on.
            source: The main folder of the version that is tested.
            scratch: A folder for files that last as long as the test.
        """
        self.project = project
        self.port = port
        self.source = source
        self.scratch = scratch

    def docker(
        self, *arguments: str, stdin: str = "", check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        """Runs the container runtime's command.

        Returns:
            How it ended and what it wrote.

        Raises:
            failures.CheckError: It failed, and was expected to work.
        """
        result = subprocess.run(
            ["docker", *arguments],
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
            env={
                **os.environ,
                "DOCGEN_PORT": str(self.port),
                "DOCGEN_BACKUP_DIR": str(self.backup_folder),
            },
            timeout=600,
        )
        if check and result.returncode != 0:
            command = " ".join(arguments)
            raise failures.CheckError(
                f"docker {command}\n{result.stderr[-4000:]}"
            )
        return result

    def compose(
        self,
        *arguments: str,
        source: pathlib.Path | None = None,
        override: pathlib.Path | None = None,
        stdin: str = "",
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        """Runs a Compose command on the test project.

        Args:
            *arguments: The command and its options.
            source: Another folder to run it from.
            override: A Compose file that changes `compose.yaml`.
            stdin: What the command reads.
            check: Whether the command has to work.

        Returns:
            How it ended and what it wrote.
        """
        files = ["-f", str(compose_file(source or self.source))]
        if override is not None:
            files += ["-f", str(override)]
        return self.docker(
            "compose",
            "--project-name",
            self.project,
            *files,
            *arguments,
            stdin=stdin,
            check=check,
        )

    def start(
        self,
        source: pathlib.Path | None = None,
        override: pathlib.Path | None = None,
    ) -> None:
        """Builds and starts the app as the README says."""
        self.compose(
            "up",
            "--build",
            "--detach",
            "--wait",
            source=source,
            override=override,
        )

    def start_app_alone(self) -> None:
        """Starts the app as people do whose converters cannot be built."""
        self.compose("up", "--detach", "--wait", "app")

    def python(self, program: str, *arguments: str) -> str:
        """Runs a program from `inside/` in the running container.

        Returns:
            What it printed.
        """
        code = (_INSIDE / program).read_text()
        command = ("exec", "-T", "app", "python", "-", *arguments)
        return self.compose(*command, stdin=code).stdout.strip()

    def python_beside(
        self, program: str, *arguments: str, user: str = ""
    ) -> str:
        """Runs a program from `inside/` in a container of its own.

        It has the app's image and data, also while the app is stopped.

        Returns:
            What it printed.
        """
        code = (_INSIDE / program).read_text()
        # The image is there, and a build would write into the answer.
        command = ["run", "--rm", "--no-deps", "-T", "--pull", "never"]
        if user:
            command += ["--user", user]
        command += ["app", "python", "-", *arguments]
        return self.compose(*command, stdin=code).stdout.strip()

    @property
    def backup_folder(self) -> pathlib.Path:
        """The folder that copies are saved in."""
        return self.scratch / "backup"

    def backup(
        self, *arguments: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        """Runs one command of the `backup` entry.

        Args:
            *arguments: The command, such as "save".
            check: Whether the command has to work.

        Returns:
            How it ended and what it wrote.
        """
        command = ("run", "--rm", "-T", "backup", *arguments)
        return self.compose(*command, check=check)

    def _as_root_on_backups(self, *command: str) -> None:
        self.docker(
            "run",
            "--rm",
            "--user",
            "0",
            "--network",
            "none",
            "--security-opt",
            "label=disable",
            "--volume",
            f"{self.backup_folder}:/backup",
            f"{self.project}-app",
            *command,
        )

    def make_backup_folder(self) -> None:
        """Creates the folder for copies, owned by the app's user."""
        self.backup_folder.mkdir()
        self._as_root_on_backups("chown", "10001:10001", "/backup")

    def sibling(self, suffix: str) -> Stack:
        """Names a second test project, beside this one.

        Returns:
            The project, which has nothing yet.
        """
        return Stack(
            f"{self.project}-{suffix}",
            self.port,
            self.source,
            self.scratch / suffix,
        )

    def python_outside(self, program: str, service: str) -> str:
        """Runs a program from `inside/` that watches a service's container.

        It gets the service's process number. A converter ends every other
        process in its own container, so the program must not run there.

        Returns:
            What it printed.

        Raises:
            failures.CheckError: The runtime described the container otherwise.
        """
        state = self.inspect(service).get("State")
        if not isinstance(state, dict):
            raise failures.CheckError(f"{service} has no state")
        return self.docker(
            "run",
            "--rm",
            "--interactive",
            "--network",
            "none",
            "--pid",
            "host",
            "--cgroupns",
            "host",
            f"{self.project}-app",
            "python",
            "-",
            str(state.get("Pid")),
            stdin=(_INSIDE / program).read_text(),
        ).stdout

    def python_on_a_small_disk(self, program: str) -> str:
        """Runs a program from `inside/` with a small disk at /full.

        Returns:
            What it printed.
        """
        return self.docker(
            "run",
            "--rm",
            "--interactive",
            "--network",
            "none",
            "--tmpfs",
            "/full:size=2m,mode=1777",
            "--env",
            "DOCGEN_DATA_DIR=/full/data",
            f"{self.project}-app",
            "python",
            "-",
            stdin=(_INSIDE / program).read_text(),
        ).stdout.strip()

    def inspect(self, service: str = "app") -> dict[str, object]:
        """Reads how the runtime set up a service's container.

        Returns:
            What `docker inspect` says about it.

        Raises:
            failures.CheckError: It has no container, or another shape came.
        """
        identifier = self.compose("ps", "--all", "--quiet", service).stdout
        failures.require(identifier.strip(), f"{service} has no container")
        answer: object = json.loads(
            self.docker("inspect", identifier.strip()).stdout
        )
        if not (isinstance(answer, list) and isinstance(answer[0], dict)):
            raise failures.CheckError("docker inspect gave another shape")
        described: dict[str, object] = answer[0]
        return described

    def logs(self) -> str:
        """Reads what the app's container has logged.

        Returns:
            The lines.
        """
        return self.compose("logs", "--no-color", "app").stdout

    def show_logs(self) -> None:
        """Prints the end of the log, to explain a failure."""
        result = self.compose("logs", "--no-color", "--tail", "30", check=False)
        print(result.stdout, file=sys.stderr)

    def require_unused(self) -> None:
        """Makes sure that the test cannot touch anyone's data.

        Raises:
            failures.CheckError: The project is the app's own, or has data or
                containers.
        """
        failures.require(
            self.project != OWN_PROJECT,
            f"{OWN_PROJECT} holds real templates. Use another test project.",
        )
        volumes = self.docker(
            "volume", "ls", "--quiet", "--filter", f"name={self.project}_"
        )
        failures.require(
            not volumes.stdout.strip(),
            f"the project {self.project} already has data, so it is not used",
        )
        containers = self.docker(
            "ps",
            "--all",
            "--quiet",
            "--filter",
            f"label=com.docker.compose.project={self.project}",
        )
        failures.require(
            not containers.stdout.strip(),
            f"the project {self.project} already has containers, so it is not"
            " used",
        )

    def remove(self) -> None:
        """Removes the test project's containers, image and data.

        Also the copies, which only root may remove.
        """
        if self.backup_folder.is_dir():
            self._as_root_on_backups(
                "find", "/backup", "-mindepth", "1", "-delete"
            )
        self.compose(
            "down",
            "--volumes",
            "--rmi",
            "all",
            "--remove-orphans",
            check=False,
        )
