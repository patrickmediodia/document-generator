"""Checks what the ignore files let into the images."""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_every_app_folder_has_a_line() -> None:
    """Podman does not look into folders for a `**` pattern."""
    ignore = ROOT / "docker/app.Dockerfile.dockerignore"
    listed = ignore.read_text(encoding="utf-8").splitlines()
    needed = {
        f"!{path.parent.relative_to(ROOT).as_posix()}/*.py"
        for path in (ROOT / "backend/api/app").rglob("*.py")
    }

    missing = sorted(needed - set(listed))

    assert not missing, f"Add to {ignore.name}:\n" + "\n".join(missing)


def test_main_folder_has_no_ignore_file() -> None:
    """`podman compose` would use it instead of the one beside a Dockerfile."""
    assert not (ROOT / ".dockerignore").exists()
