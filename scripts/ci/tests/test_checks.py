"""Exercise the check commands in isolated Git worktrees."""

import os
import pathlib
import subprocess
import sys

import pytest

CHECKS = pathlib.Path(__file__).resolve().parents[1]


def _run(
    root: pathlib.Path, checker: str, files: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    """Run a checker against tracked fixture files.

    Returns:
        The completed checker process and captured diagnostics.
    """
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "--force", "."], cwd=root, check=True)
    return subprocess.run(
        [sys.executable, str(CHECKS / checker)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("extension", [".py", ".pyi"])
def test_noqa_comment(tmp_path: pathlib.Path, extension: str) -> None:
    """Reject directives in source and stubs."""
    result = _run(
        tmp_path,
        "check_noqa.py",
        {f"nested/example{extension}": "x = 1  # noqa: E501\n"},
    )
    assert result.returncode == 1
    assert "nested/example" in result.stderr
    assert "remove the noqa directive" in result.stderr


def test_noqa_string(tmp_path: pathlib.Path) -> None:
    """Accept directive-like text in a string."""
    result = _run(tmp_path, "check_noqa.py", {"example.py": "x = '# noqa'\n"})
    assert result.returncode == 0


@pytest.mark.parametrize(
    "name",
    [
        "backend/test_missed.py",
        "scripts/other/missed_test.py",
        "frontend/app.test.tsx",
        "tests/missed.spec.ts",
        "frontend/tests/e2e/missed.spec.ts",
        "other/example.test.js",
        "other/example.spec.mts",
        "backend/api/tests/build/test_missed.py",
        "frontend/src/node_modules/missed.test.ts",
        "tests/e2e/node_modules/missed.spec.ts",
    ],
)
def test_misplaced_test(tmp_path: pathlib.Path, name: str) -> None:
    """Reject tests outside the configured suite directories."""
    result = _run(tmp_path, "check_test_scopes.py", {name: ""})
    assert result.returncode == 1
    assert f"{name}: move test into a covered suite" in result.stderr


@pytest.mark.parametrize(
    "directory",
    ["__pycache__", "virtualenv/nested", "conda/nested"],
)
def test_pytest_exclusions(tmp_path: pathlib.Path, directory: str) -> None:
    """Reject tracked tests in pytest-excluded directories."""
    missed = f"backend/api/tests/{directory}/test_missed.py"
    result = _run(
        tmp_path,
        "check_test_scopes.py",
        {
            missed: "def test_missed(): pass\n",
            "backend/api/tests/test_visible.py": "def test_visible(): pass\n",
            "backend/api/tests/virtualenv/pyvenv.cfg": "",
            "backend/api/tests/conda/conda-meta/history": "",
        },
    )
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
        cwd=tmp_path / "backend/api",
        capture_output=True,
        text=True,
        check=False,
    )
    assert collected.returncode == 0
    assert "test_visible.py::test_visible" in collected.stdout
    assert "test_missed" not in collected.stdout
    assert result.returncode == 1
    assert f"{missed}: move test into a covered suite" in result.stderr


def test_valid_test_scopes(tmp_path: pathlib.Path) -> None:
    """Accept test files in the existing and new test suites."""
    names = (
        "backend/api/tests/unit/test_example.py",
        "scripts/pylint_plugins/tests/example_test.py",
        "scripts/ci/tests/test_checks.py",
        "backend/converter/tests/test_safety.py",
        "frontend/src/example.test.tsx",
        "tests/e2e/example.spec.ts",
        "frontend/src/example.spec.cts",
        "tests/e2e/example.test.mjs",
        "frontend/src/cypress/example.test.ts",
        "frontend/src/dist/example.test.ts",
        "frontend/src/.cache/example.test.ts",
        "frontend/src/vitest.config.test.ts",
    )
    result = _run(tmp_path, "check_test_scopes.py", dict.fromkeys(names, ""))
    assert result.returncode == 0


@pytest.mark.parametrize(
    ("source", "diagnostic"),
    [
        (
            "#!/bin/sh\nitems=(a b)\nprintf '%s\\n' \"$items\"\n",
            "SC3030",
        ),
        (
            "#!/bin/sh\nvalue='a b'\nprintf '%s\\n' $value\n",
            "SC2086",
        ),
        (
            "#!/bin/sh\nif true; then\n    echo ok\nfi\n",
            "-    echo ok\n+  echo ok",
        ),
    ],
)
def test_invalid_shell(
    tmp_path: pathlib.Path, source: str, diagnostic: str
) -> None:
    """Reject wrong dialect, lint failures and formatting failures."""
    result = _run(tmp_path, "check_shell.py", {"tool.sh": source})
    assert result.returncode == 1
    assert "tool.sh" in result.stdout
    assert diagnostic in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("source", "diagnostic"),
    [
        ("jobs: [\n", "expected the node content"),
        (
            "jobs:\n  check:\n    steps:\n      - run: 7\n",
            "expected a run string",
        ),
        ("jobs:\n  check:\n    steps:\n      - run: echo $value\n", "SC2086"),
    ],
)
def test_invalid_workflow(
    tmp_path: pathlib.Path, source: str, diagnostic: str
) -> None:
    """Reject malformed YAML, invalid run fields and Bash lint issues."""
    result = _run(
        tmp_path, "check_shell.py", {".github/workflows/ci.yml": source}
    )
    assert result.returncode == 1
    assert ".github/workflows/ci.yml" in result.stdout + result.stderr
    assert diagnostic in result.stdout + result.stderr


@pytest.mark.parametrize(
    "run",
    [
        "|\n          echo one\n          echo two",
        "echo one; echo two",
        "echo one && echo two",
        "echo one | cat",
        'echo "$(date)"',
        "export NAME=value",
    ],
)
def test_workflow_run_of_more_than_one_command(
    tmp_path: pathlib.Path, run: str
) -> None:
    """Reject run steps whose commands belong in a script."""
    result = _run(
        tmp_path,
        "check_shell.py",
        {
            ".github/workflows/ci.yml": (
                f"jobs:\n  check:\n    steps:\n      - run: {run}\n"
            )
        },
    )
    assert result.returncode == 1
    assert "step 1: run one command" in result.stderr


def test_duplicate_workflow_keys(tmp_path: pathlib.Path) -> None:
    """Reject duplicate mapping keys before any shell checks run."""
    result = _run(
        tmp_path,
        "check_shell.py",
        {
            ".github/workflows/ci.yml": (
                "jobs:\n  check:\n    steps:\n"
                "      - run: echo $other\n"
                "        run: echo ok\n"
            )
        },
    )
    assert result.returncode == 1
    assert ".github/workflows/ci.yml" in result.stderr
    assert "duplicate mapping key 'run'" in result.stderr
    assert "shellcheck:" not in result.stdout


def test_workflow_anchors(tmp_path: pathlib.Path) -> None:
    """Permit aliases and explicit overrides of merged mapping defaults."""
    result = _run(
        tmp_path,
        "check_shell.py",
        {
            ".github/workflows/ci.yml": (
                "jobs:\n  check:\n    steps:\n"
                "      - &base\n        run: echo base\n"
                "      - *base\n"
                "      - <<: *base\n        run: echo override\n"
            )
        },
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "step 3" in result.stdout


def test_valid_shell(tmp_path: pathlib.Path) -> None:
    """Accept POSIX scripts and Bash workflow snippets without running them."""
    files = {
        "tool.sh": "#!/bin/sh\nif true; then\n  exit 12\nfi\n",
        "bin/tool": "#!/bin/bash\nexit 12\n",
        ".github/workflows/ci.yml": (
            "jobs:\n  check:\n    steps:\n      - run: >-\n"
            '          printf %s "${GITHUB_SHA}"\n'
            '          >>"${GITHUB_OUTPUT}"\n'
        ),
    }
    result = _run(tmp_path, "check_shell.py", files)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "bin/tool" in result.stdout
    assert ".github/workflows/ci.yml" in result.stdout


def test_missing_shell_tools(tmp_path: pathlib.Path) -> None:
    """Fail when required tools cannot be located."""
    result = subprocess.run(
        [sys.executable, str(CHECKS / "check_shell.py")],
        cwd=tmp_path,
        env={**os.environ, "PATH": ""},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "Required shell tool not found" in result.stderr


@pytest.mark.parametrize(
    "files",
    [
        {"page.tsx": "// The page.\nimport 'a';\n"},
        {"page.ts": "/*\n * The page.\n */\n"},
        {"page.ts": "/** The page. */\n"},
        {"run.sh": "#!/bin/sh\n# Runs it.\ntrue\n"},
        {"run.py": '"""Runs it."""\n'},
        {"page.test.tsx": "import 'a';\n", "test_run.py": "x = 1\n"},
    ],
)
def test_first_line(tmp_path: pathlib.Path, files: dict[str, str]) -> None:
    """Accept a described file, and leave tests alone."""
    result = _run(tmp_path, "check_first_lines.py", files)
    assert result.returncode == 0


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("page.tsx", "import 'a';\n// The page.\n"),
        ("page.ts", '/// <reference types="node" />\nimport "a";\n'),
        ("page.js", "// eslint-disable-next-line x -- why\n"),
        ("run.sh", "#!/bin/sh\nset -eu\n"),
        ("run.py", "import os\n"),
        ("empty.ts", "//\n"),
        ("type.py", "# type: ignore\n"),
        ("lint.py", "# pylint: disable=x\n"),
        ("quiet.py", "# noqa: D100\n"),
        ("pretty.ts", "// prettier-ignore\n"),
        ("global.js", "/* global window */\n"),
        ("block.ts", "/** eslint-disable */\n"),
        ("lines.ts", "/*\n * eslint-disable\n */\n"),
    ],
)
def test_no_first_line(tmp_path: pathlib.Path, name: str, content: str) -> None:
    """Reject a file that does not open with its job."""
    result = _run(tmp_path, "check_first_lines.py", {name: content})
    assert result.returncode == 1
    assert name in result.stderr
