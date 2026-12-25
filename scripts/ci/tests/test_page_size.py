"""Exercise the page size check on small made-up builds."""

import gzip
import json
import pathlib
import random
import subprocess
import sys

import pytest

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check_page_size.py"

# The entry that index.html loads, and a part that it loads later.
APP = {"file": "app.js", "isEntry": True}
FORM = {"file": "form.js", "isDynamicEntry": True, "imports": ["index.html"]}


def _bytes_of_size(compressed: int) -> bytes:
    """Makes content that takes exactly this many bytes when compressed.

    Returns:
        Noise, which compression only adds its own few bytes to.
    """
    noise = random.Random(0).randbytes(compressed)
    content = noise[: 2 * compressed - len(gzip.compress(noise))]
    assert len(gzip.compress(content)) == compressed
    return content


def _run(
    build: pathlib.Path,
    manifest: dict[str, object],
    sizes: dict[str, int],
) -> subprocess.CompletedProcess[str]:
    """Write a build and check it.

    Returns:
        The completed checker process and its output.
    """
    (build / ".vite").mkdir()
    (build / ".vite" / "manifest.json").write_text(json.dumps(manifest))
    (build / "index.html").write_text(
        '<script type="module" src="/app.js"></script>'
    )
    for name, size in sizes.items():
        (build / name).write_bytes(_bytes_of_size(size))
    return _check(build)


def _check(build: pathlib.Path) -> subprocess.CompletedProcess[str]:
    """Run the checker on a folder.

    Returns:
        The completed checker process and its output.
    """
    return subprocess.run(
        [sys.executable, str(CHECK), str(build)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_each_size_is_printed_with_its_limit(tmp_path: pathlib.Path) -> None:
    """Report the first load and each later part."""
    result = _run(
        tmp_path,
        {"index.html": APP, "form.tsx": FORM},
        {"app.js": 100_000, "form.js": 20_000},
    )
    assert result.returncode == 0
    assert "First load: 100.0 kB" in result.stdout
    assert "The limit is 185.0 kB" in result.stdout
    assert "Loads later, form.tsx: 20.0 kB" in result.stdout
    assert "The limit is 30.0 kB" in result.stdout


@pytest.mark.parametrize(("size", "code"), [(185_000, 0), (185_001, 1)])
def test_first_load_limit(tmp_path: pathlib.Path, size: int, code: int) -> None:
    """Accept the first load at its limit, and reject one byte more."""
    result = _run(tmp_path, {"index.html": APP}, {"app.js": size})
    assert result.returncode == code


@pytest.mark.parametrize(("size", "code"), [(30_000, 0), (30_001, 1)])
def test_later_part_limit(tmp_path: pathlib.Path, size: int, code: int) -> None:
    """Accept a later part at its limit, and reject one byte more."""
    result = _run(
        tmp_path,
        {"index.html": APP, "form.tsx": FORM},
        {"app.js": 1000, "form.js": size},
    )
    assert result.returncode == code


@pytest.mark.parametrize("kind", ["imports", "css"])
def test_first_load_includes_what_the_entry_needs(
    tmp_path: pathlib.Path, kind: str
) -> None:
    """Count static imports and styles with the entry that needs them."""
    needed = "_other" if kind == "imports" else "other.js"
    result = _run(
        tmp_path,
        {
            "index.html": {**APP, kind: [needed]},
            "_other": {"file": "other.js"},
        },
        {"app.js": 100_000, "other.js": 90_000},
    )
    assert result.returncode == 1
    assert "First load: 190.0 kB" in result.stderr


def test_splitting_a_part_does_not_make_room(tmp_path: pathlib.Path) -> None:
    """Count all the files that one part adds, and count shared ones in each."""
    shared = {**FORM, "imports": ["index.html", "_shared"]}
    result = _run(
        tmp_path,
        {
            "index.html": APP,
            "form.tsx": shared,
            "help.tsx": {**shared, "file": "help.js"},
            "_shared": {"file": "shared.js"},
        },
        {
            "app.js": 1000,
            "form.js": 20_000,
            "help.js": 5000,
            "shared.js": 11_000,
        },
    )
    assert result.returncode == 1
    assert "Loads later, form.tsx: 31.0 kB" in result.stderr
    assert "Loads later, help.tsx: 16.0 kB" in result.stdout
    assert "First load: 1.0 kB" in result.stdout


def test_file_that_belongs_to_nothing(tmp_path: pathlib.Path) -> None:
    """Reject a file that no limit would count."""
    result = _run(
        tmp_path, {"index.html": APP}, {"app.js": 1000, "stray.css": 1000}
    )
    assert result.returncode == 1
    assert "stray.css is in no part" in result.stderr


@pytest.mark.parametrize("missing", ["index.html", ".vite/manifest.json"])
def test_folder_without_a_build(tmp_path: pathlib.Path, missing: str) -> None:
    """Reject a folder with nothing to measure, such as a wrong path."""
    _run(tmp_path, {"index.html": APP}, {"app.js": 1000})
    (tmp_path / missing).unlink()
    result = _check(tmp_path)
    assert result.returncode == 1
    assert "nothing was measured" in result.stderr
