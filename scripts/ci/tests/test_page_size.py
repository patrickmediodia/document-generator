"""Exercise the page size check on small made-up builds."""

import pathlib
import random
import subprocess
import sys

import pytest

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check_page_size.py"


def _run(
    build: pathlib.Path, sizes: dict[str, int]
) -> subprocess.CompletedProcess[str]:
    """Check a build of files that do not compress.

    Returns:
        The completed checker process and its output.
    """
    noise = random.Random(0)
    for name, size in sizes.items():
        path = build / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(noise.randbytes(size))
    return subprocess.run(
        [sys.executable, str(CHECK), str(build)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_build_within_the_limit(tmp_path: pathlib.Path) -> None:
    """Accept a small page and report its size."""
    result = _run(tmp_path, {"assets/app.js": 100_000})
    assert result.returncode == 0
    assert "100.1 kB" in result.stdout
    assert "185.0 kB" in result.stdout


def test_scripts_and_styles_count_together(tmp_path: pathlib.Path) -> None:
    """Reject a page whose files are only too large as a whole."""
    result = _run(
        tmp_path, {"assets/app.js": 100_000, "assets/app.css": 90_000}
    )
    assert result.returncode == 1
    assert "190.1 kB" in result.stderr
    assert "185.0 kB" in result.stderr


def test_other_files_do_not_count(tmp_path: pathlib.Path) -> None:
    """Count only JavaScript and CSS."""
    result = _run(tmp_path, {"assets/app.js": 1000, "logo.png": 200_000})
    assert result.returncode == 0


@pytest.mark.parametrize("sizes", [{}, {"index.html": 1000}])
def test_build_without_a_page(
    tmp_path: pathlib.Path, sizes: dict[str, int]
) -> None:
    """Reject a folder with nothing to measure, such as a wrong path."""
    result = _run(tmp_path, sizes)
    assert result.returncode == 1
    assert "No JavaScript or CSS" in result.stderr
