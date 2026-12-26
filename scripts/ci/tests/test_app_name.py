"""Exercise the app name check in isolated Git worktrees."""

import json
import pathlib
import subprocess
import sys

import pytest

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check_app_name.py"
NAME_FILE = "frontend/src/app-name.json"
NAME = "Quux Ledger"
# In two parts, as the check reads this file too.
_OLD_WORDS = ("Documents", "Generator")
OLD_NAME = " ".join(_OLD_WORDS)


def _run(
    root: pathlib.Path,
    files: dict[str, str] | None = None,
    name: str = NAME,
    heading: str = NAME,
) -> subprocess.CompletedProcess[str]:
    """Run the check against tracked fixture files.

    Returns:
        The completed checker process and captured diagnostics.
    """
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    tracked = {
        NAME_FILE: json.dumps({"appName": name}),
        "README.md": f"# {heading}\n\nThe app fills in forms.\n",
        **(files or {}),
    }
    for path, content in tracked.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "--force", "."], cwd=root, check=True)
    return subprocess.run(
        [sys.executable, str(CHECK)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def test_name_in_its_place_only(tmp_path: pathlib.Path) -> None:
    """Accept the name in its file and in the README's heading."""
    result = _run(tmp_path)

    assert result.returncode == 0, result.stderr


def test_other_heading(tmp_path: pathlib.Path) -> None:
    """A new name leaves the heading as the only other thing to change."""
    result = _run(tmp_path, heading="Form Filler")

    assert result.returncode == 1
    assert result.stderr.splitlines() == [
        f"README.md:1: make the heading '# {NAME}', the name in {NAME_FILE}"
    ]


@pytest.mark.parametrize(
    "written",
    [
        NAME,
        "quux ledger",
        "Quux\nLedger",
        "QuuxLedger",
        "quux-ledger-frontend",
        OLD_NAME,
        OLD_NAME.replace("s ", " "),
        OLD_NAME.lower().replace(" ", "-") + "-frontend",
        OLD_NAME.replace(" ", "_"),
    ],
)
def test_name_written_elsewhere(tmp_path: pathlib.Path, written: str) -> None:
    """Reject the name and the old name, however their words are joined."""
    result = _run(tmp_path, {"docs/guide.md": f"Guide\nSee {written} now.\n"})

    assert result.returncode == 1
    assert "docs/guide.md:2: " in result.stderr


def test_second_heading(tmp_path: pathlib.Path) -> None:
    """Only the README's first line may repeat the name."""
    result = _run(tmp_path, {"README.md": f"# {NAME}\n\n{NAME} fills.\n"})

    assert result.returncode == 1
    assert "README.md:3: " in result.stderr


@pytest.mark.parametrize(
    "kept",
    [
        "name: documents-generator",
        "volume documents-generator_templates",
        "`documents-generator-test`",
        "project documents-generator-speed on",
        "gh --repo patrickmediodia/document-generator",
        "https://github.com/patrickmediodia/quux-ledger/pull/1",
        "DOCGEN_DATA_DIR=/data",
    ],
)
def test_names_that_stay(tmp_path: pathlib.Path, kept: str) -> None:
    """Accept the Compose names, the GitHub address and the settings."""
    result = _run(tmp_path, {"docs/guide.md": kept})

    assert result.returncode == 0, result.stderr


def test_left_alone(tmp_path: pathlib.Path) -> None:
    """Pass over the vendored workflow and files that are not text."""
    result = _run(
        tmp_path,
        {".workflow-kit/a.md": NAME, "picture.png": f"\0{NAME}"},
    )

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", ["", "  "])
def test_no_name(tmp_path: pathlib.Path, name: str) -> None:
    """Fail on an empty name, which every file would seem to hold."""
    result = _run(tmp_path, name=name)

    assert result.returncode == 1
    assert f"{NAME_FILE}: give appName a name" in result.stderr
