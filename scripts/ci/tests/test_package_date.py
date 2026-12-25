"""Exercise the check that the converter's packages are recent."""

import datetime
import pathlib
import subprocess
import sys

import pytest

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check_package_date.py"
TODAY = datetime.date(2027, 3, 1)


def _run(
    folder: pathlib.Path, content: str
) -> subprocess.CompletedProcess[str]:
    """Check a Dockerfile with this content on a fixed day.

    Returns:
        The completed checker process and its output.
    """
    path = folder / "Dockerfile"
    path.write_text(content)
    return subprocess.run(
        [sys.executable, str(CHECK), str(path), TODAY.isoformat()],
        capture_output=True,
        text=True,
        check=False,
    )


def _dated(age: int) -> str:
    day = TODAY - datetime.timedelta(days=age)
    return f"FROM base\nENV PACKAGES_UPDATED={day.isoformat()}\nRUN true\n"


@pytest.mark.parametrize(("age", "status"), [(0, 0), (35, 0), (36, 1)])
def test_age_of_the_date(tmp_path: pathlib.Path, age: int, status: int) -> None:
    """A date may be up to 35 days old."""
    result = _run(tmp_path, _dated(age))
    assert result.returncode == status
    assert f"{age} days old" in result.stdout + result.stderr


def test_date_in_the_future(tmp_path: pathlib.Path) -> None:
    """A date that has not come yet is a mistake."""
    result = _run(tmp_path, _dated(-1))
    assert result.returncode == 1
    assert "in the future" in result.stderr


@pytest.mark.parametrize(
    "content",
    [
        "FROM base\n",
        "ENV PACKAGES_UPDATED=soon\n",
        "# PACKAGES_UPDATED=2027-03-01",
    ],
)
def test_no_date(tmp_path: pathlib.Path, content: str) -> None:
    """A missing date cannot pass as a recent one."""
    result = _run(tmp_path, content)
    assert result.returncode == 1
    assert "has no date" in result.stderr
