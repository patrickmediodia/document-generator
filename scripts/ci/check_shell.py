"""Check tracked shell files and inline workflow Bash without executing them.

A workflow's run step is one command, so that what it does is in a script.
"""

from collections.abc import Hashable, Iterator
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

import yaml
import yaml.constructor
import yaml.nodes

SHELL_EXTENSIONS = frozenset({".sh", ".bash", ".dash", ".ksh"})
SHELL_SHEBANG = re.compile(
    rb"^#!\s*(?:\S*/)?(?:env\s+(?:-S\s+)?)?"
    rb"(?:bash|sh|dash|ksh)(?:\s|$)"
)
TOOLS = ("shellcheck", "shfmt")
SHFMT_OPTIONS = ("-d", "-i", "2", "-ci", "-bn")


class WorkflowLoader(yaml.SafeLoader):
    """Preserve safe YAML loading while rejecting duplicate explicit keys."""

    def __init__(self, stream: str) -> None:
        """Initialize the parser and track validated mapping nodes."""
        super().__init__(stream)
        self._checked_mappings: set[yaml.nodes.MappingNode] = set()

    def flatten_mapping(self, node: yaml.nodes.MappingNode) -> None:
        """Validate explicit keys before resolving YAML merge aliases.

        Raises:
            yaml.constructor.ConstructorError: If a mapping repeats a key.
        """
        if node not in self._checked_mappings:
            self._checked_mappings.add(node)
            self._check_keys(node)
        super().flatten_mapping(node)

    def _check_keys(self, node: yaml.nodes.MappingNode) -> None:
        """Reject duplicate keys within a single explicit mapping.

        Raises:
            yaml.constructor.ConstructorError: If a key is duplicated.
        """
        keys: set[tuple[bool, Hashable]] = set()
        for key_node, _ in node.value:
            merge = key_node.tag == "tag:yaml.org,2002:merge"
            key: object
            if merge or key_node.tag == "tag:yaml.org,2002:value":
                key = key_node.value
            else:
                key = self.construct_object(key_node)
            if not isinstance(key, Hashable):
                continue  # SafeLoader rejects unhashable keys.
            entry = (merge, key)
            if entry in keys:
                raise yaml.constructor.ConstructorError(
                    "while checking workflow mapping",
                    node.start_mark,
                    f"duplicate mapping key {key!r}",
                    key_node.start_mark,
                )
            keys.add(entry)


def tracked_paths() -> Iterator[pathlib.Path]:
    """Yield paths tracked by Git."""
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], capture_output=True, check=True
    ).stdout
    for name in tracked.split(b"\0"):
        if not name:
            continue
        yield pathlib.Path(os.fsdecode(name))


def tracked_scripts() -> Iterator[pathlib.Path]:
    """Find tracked shell files by extension or interpreter shebang."""
    for path in tracked_paths():
        if path.suffix in SHELL_EXTENSIONS:
            yield path
        elif path.is_file():
            with path.open("rb") as stream:
                if SHELL_SHEBANG.match(stream.readline()):
                    yield path


def workflow_paths() -> Iterator[pathlib.Path]:
    """Find tracked GitHub Actions workflows."""
    for path in tracked_paths():
        if path.parent == pathlib.Path(".github/workflows") and path.suffix in {
            ".yml",
            ".yaml",
        }:
            yield path


def mapping(value: object, location: str) -> dict[object, object]:
    """Require a YAML mapping where the workflow schema expects one.

    Returns:
        The original dictionary.

    Raises:
        TypeError: If the value is not a dictionary.
    """
    if not isinstance(value, dict):
        raise TypeError(f"{location}: expected a mapping")
    return value


def default_shell(scope: dict[object, object], inherited: str) -> str:
    """Resolve run-shell defaults for a workflow or job.

    Returns:
        The configured shell command or the inherited default.

    Raises:
        TypeError: If the defaults or run settings are not mappings
            or the shell command is not a string.
    """
    defaults = mapping(scope.get("defaults", {}), "defaults")
    run = mapping(defaults.get("run", {}), "defaults.run")
    shell = run.get("shell", inherited)
    if not isinstance(shell, str):
        raise TypeError("defaults.run.shell: expected a shell command")
    return shell


def bash_shell(shell: object) -> bool:
    """Recognize Bash shorthands and explicit Bash command templates.

    Returns:
        True if the command names bash, with or without a path.

    Raises:
        ValueError: If the shell is not a nonempty command string
            or has invalid quoting or escaping.
    """
    if not isinstance(shell, str) or not shell.strip():
        raise ValueError("step shell: expected a shell command")
    command = shlex.split(shell)[0]
    return pathlib.PurePath(command).name == "bash"


def workflow_scripts(path: pathlib.Path) -> Iterator[tuple[str, str]]:
    """Yield source labels and Bash snippets from workflow run steps.

    Raises:
        OSError: If the workflow file cannot be read.
        yaml.YAMLError: If the workflow contains invalid YAML.
        TypeError: If a workflow field has the wrong type for parsing.
        ValueError: If a step has an invalid shell command.
    """
    workflow = mapping(
        yaml.load(path.read_text(), Loader=WorkflowLoader), str(path)
    )
    jobs = mapping(workflow.get("jobs"), "jobs")
    for job_name, value in jobs.items():
        job = mapping(value, f"job {job_name}")
        # Reusable workflows have no local run steps.
        steps = job.get("steps", [])
        if not isinstance(steps, list):
            raise TypeError(f"job {job_name}: expected a steps list")
        runner = job.get("runs-on", "")
        default = (
            "pwsh"
            if isinstance(runner, str) and runner.startswith("windows-")
            else "bash"
        )
        shell = default_shell(job, default_shell(workflow, default))
        for index, step_value in enumerate(steps, start=1):
            step = mapping(step_value, f"job {job_name} step {index}")
            if "run" not in step:
                continue
            label = f"{path} job {job_name} step {index}"
            run = step["run"]
            if not isinstance(run, str):
                raise TypeError(f"{label}: expected a run string")
            if bash_shell(step.get("shell", shell)):
                yield label, run if run.endswith("\n") else run + "\n"


def commands_inside(node: object) -> bool:
    """Look for a command substitution anywhere in a parsed command.

    Returns:
        True if the node or anything below it runs commands of its own.
    """
    if isinstance(node, dict):
        if node.get("Type") in {"CmdSubst", "ProcSubst"}:
            return True
        return any(map(commands_inside, node.values()))
    return isinstance(node, list) and any(map(commands_inside, node))


def one_command(source: str) -> bool:
    """Check that a snippet is one line that runs one program.

    Returns:
        True for a simple command without command substitutions.
    """
    if len(source.strip().splitlines()) != 1:
        return False
    result = subprocess.run(
        ["shfmt", "-ln=bash", "--to-json"],
        input=source,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return False
    statements = json.loads(result.stdout).get("Stmts", [])
    return (
        len(statements) == 1
        and statements[0].get("Cmd", {}).get("Type") == "CallExpr"
        and not commands_inside(statements)
    )


def check_source(
    label: str, *, arguments: tuple[str, ...], source: str | None = None
) -> bool:
    """Run both read-only checks, supplying inline snippets through stdin.

    Returns:
        True if both ShellCheck and shfmt exit successfully.
    """
    checker_options: tuple[str, ...] = ()
    formatter_options: tuple[str, ...] = SHFMT_OPTIONS
    if source is not None:
        checker_options = ("--shell=bash",)
        formatter_options += ("-ln=bash",)
    failed = False
    for tool, options in zip(
        TOOLS, (checker_options, formatter_options), strict=True
    ):
        print(f"{tool}: {label}", flush=True)
        result = subprocess.run(
            [tool, *options, *arguments],
            input=source,
            text=True,
            check=False,
        )
        failed |= result.returncode != 0
    return not failed


def main() -> int:
    """Check tracked shell files and workflow commands.

    Returns:
        Zero if both tools pass, one for failures or incomplete checks.
    """
    for tool in TOOLS:
        if shutil.which(tool) is None:
            print(f"Required shell tool not found: {tool}", file=sys.stderr)
            return 1
    passed = True
    location = "tracked shell scripts"
    try:
        for path in tracked_scripts():
            location = str(path)
            passed &= check_source(str(path), arguments=(f"./{path}",))
        for workflow in workflow_paths():
            location = str(workflow)
            for label, source in workflow_scripts(workflow):
                passed &= check_source(label, arguments=("-",), source=source)
                if not one_command(source):
                    print(
                        f"{label}: run one command, and put more in a script",
                        file=sys.stderr,
                    )
                    passed = False
    except (
        OSError,
        ValueError,
        TypeError,
        subprocess.SubprocessError,
        yaml.YAMLError,
    ) as error:
        print(f"Shell checks failed ({location}): {error}", file=sys.stderr)
        return 1
    return int(not passed)


if __name__ == "__main__":
    sys.exit(main())
