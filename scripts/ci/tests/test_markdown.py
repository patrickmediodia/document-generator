"""Exercise the offline Markdown check in temporary Git repositories."""

import pathlib
import subprocess
import sys

import pytest

_CHECK = pathlib.Path(__file__).resolve().parents[1] / "check_markdown.py"


def _run(root: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Check the working tree.

    Returns:
        Exit status and diagnostics.
    """
    return subprocess.run(
        [sys.executable, str(_CHECK)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture(name="project")
def _project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create linked guides and a skill.

    Returns:
        The repository root.
    """
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    files = {
        "README.md": "[read](docs/a%20b.md#h%C3%A9llo-world-1)",
        "docs/a b.md": (
            "# Héllo *world*!\n\nHéllo `world`\n---\n\n"
            "[first](#héllo-world) [root](/README.md) [docs](../docs/)\n"
            "[read](../docs/#here)\n"
            "![image](pic.png) [kit](../.workflow-kit/start.md#here)\n"
            "[mail](mailto:a@example.org) [site](https://example.org/#bad)\n"
            "[url](//example.org) `[skip](missing)`\n\n"
            "```md\n[skip](missing)\n```\n"
        ),
        "docs/pic.png": "",
        "docs/README.md": "# Here",
        "docs/sub/file.txt": "",
        ".workflow-kit/start.md": "# Here\n\n[ignore](missing)",
        "skills/demo/SKILL.md": "[go][home]\n\n[home]: ../../README.md",
        "AGENTS.md": "[go](README.md)",
    }
    for name, content in files.items():
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    return tmp_path


def test_valid(project: pathlib.Path) -> None:
    """Accept nested, repeated and formatted headings and skip examples."""
    result = _run(project)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("source", "target"),
    [
        ("README.md", "missing.md"),
        ("README.md", "docs/#gone"),
        ("README.md", "docs/sub/#here"),
        ("AGENTS.md", "docs/missing.png"),
        ("skills/demo/SKILL.md", "../../docs/a%20b.md#h%C3%A9llo-world-2"),
        ("docs/a b.md", "#missing"),
        ("README.md", "../README.md"),
        ("README.md", "untracked.md"),
        ("README.md", ".workflow-kit/start.md#missing"),
    ],
)
def test_broken(project: pathlib.Path, source: str, target: str) -> None:
    """Reject broken table links and images, including unstaged edits."""
    (project / "untracked.md").touch()
    image = "!" if target.endswith(".png") else ""
    (project / source).write_text(
        f"| Link |\n| --- |\n| {image}[go]({target}) |\n"
    )
    result = _run(project)
    assert result.returncode == 1
    assert source in result.stderr
    assert target in result.stderr
    assert "fix" in result.stderr


def test_unreadable(project: pathlib.Path) -> None:
    """Fail when the check cannot read a source."""
    (project / "AGENTS.md").write_bytes(b"\xff")
    result = _run(project)
    assert result.returncode == 1
    assert "AGENTS.md" in result.stderr
    assert "UTF-8" in result.stderr


def test_symlink(project: pathlib.Path) -> None:
    """Refuse to read a source replaced by a symbolic link."""
    source = project / "AGENTS.md"
    source.unlink()
    source.symlink_to("README.md")
    result = _run(project)
    assert result.returncode == 1
    assert "AGENTS.md" in result.stderr


def test_deleted(project: pathlib.Path) -> None:
    """Reject a tracked image missing from the working tree."""
    (project / "docs/pic.png").unlink()
    result = _run(project)
    assert result.returncode == 1
    assert "docs/a b.md" in result.stderr
    assert "pic.png" in result.stderr


@pytest.mark.parametrize("target", ["docs/", "", "#here"])
def test_image_path(project: pathlib.Path, target: str) -> None:
    """Require a file path even when the image source has a matching heading."""
    (project / "README.md").write_text(f"# Here\n\n![diagram]({target})")
    result = _run(project)
    assert result.returncode == 1
    assert (
        f"README.md: {target or '(empty image destination)'}: fix"
        in result.stderr
    )
