"""Reject tracked test files outside the project's discovery directories."""

import fnmatch
import os
import pathlib
import re
import subprocess
import sys

PYTHON_SCOPES = (
    pathlib.Path("backend/tests"),
    pathlib.Path("scripts/pylint_plugins/tests"),
    pathlib.Path("scripts/ci/tests"),
)
VITEST_SCOPE = pathlib.Path("frontend/src")
PLAYWRIGHT_SCOPE = pathlib.Path("frontend/tests/e2e")
# Defaults from the locked pytest, Vitest and Playwright versions.
PYTEST_EXCLUDED_DIRS = (
    "*.egg",
    ".*",
    "_darcs",
    "__pycache__",
    "build",
    "CVS",
    "dist",
    "node_modules",
    "venv",
    "{arch}",
)
VITEST_EXCLUDED_DIRS = frozenset(
    {
        "node_modules",
        "dist",
        "cypress",
        ".idea",
        ".git",
        ".cache",
        ".output",
        ".temp",
    }
)
VITEST_EXCLUDED_CONFIG = re.compile(
    r"^(?:karma|rollup|webpack|vite|vitest|jest|ava|babel|nyc|cypress|"
    r"tsup|build|eslint|prettier)\.config\."
)
FRONTEND_TEST = re.compile(r"\.(?:test|spec)\.[cm]?[jt]sx?$")


def outside_pytest_scope(path: pathlib.Path) -> bool:
    """Match pytest's directory exclusions below the supplied suite roots.

    Returns:
        True if pytest would not discover the test at this path.
    """
    for parent in path.parents:
        if parent in PYTHON_SCOPES:
            return False
        if any(
            fnmatch.fnmatchcase(parent.name, pattern)
            for pattern in PYTEST_EXCLUDED_DIRS
        ):
            return True
        if (parent / "pyvenv.cfg").is_file() or (
            parent / "conda-meta/history"
        ).is_file():
            return True
    return True


def outside_test_scope(path: pathlib.Path) -> bool:
    """Check placement against the test runner filename conventions.

    Returns:
        True for recognized test filenames outside their suite directories.
    """
    if path.match("test_*.py") or path.match("*_test.py"):
        return outside_pytest_scope(path)
    if FRONTEND_TEST.search(path.name):
        if path.is_relative_to(VITEST_SCOPE):
            return bool(
                VITEST_EXCLUDED_DIRS.intersection(path.parts[:-1])
                or VITEST_EXCLUDED_CONFIG.match(path.name)
            )
        if path.is_relative_to(PLAYWRIGHT_SCOPE):
            return "node_modules" in path.parts[:-1]
        return True
    return False


def main() -> int:
    """Inspect every Git-tracked filename.

    Returns:
        Zero for valid placement, one for misplaced tests or scan failure.
    """
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "-z"], capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Cannot list tracked tests: {error}", file=sys.stderr)
        return 1

    status = 0
    for name in tracked.split(b"\0"):
        if name and outside_test_scope(pathlib.Path(os.fsdecode(name))):
            print(
                f"{os.fsdecode(name)}: move test into a covered suite "
                "or update the discovery scope and CI coverage",
                file=sys.stderr,
            )
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
