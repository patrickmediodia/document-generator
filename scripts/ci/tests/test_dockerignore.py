"""Checks that every Python folder of the app can enter the image."""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_every_app_folder_has_a_line() -> None:
    """Podman does not look into folders for a `**` pattern."""
    listed = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    needed = {
        f"!{path.parent.relative_to(ROOT).as_posix()}/*.py"
        for path in (ROOT / "backend/api/app").rglob("*.py")
    }

    missing = sorted(needed - set(listed))

    assert not missing, "Add to .dockerignore:\n" + "\n".join(missing)
