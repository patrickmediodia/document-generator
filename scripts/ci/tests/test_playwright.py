"""Checks how the two suite scripts launch Playwright and handle failures."""

import json
import os
import pathlib
import shutil
import subprocess

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[3]


def _command(path: pathlib.Path, body: str) -> None:
    """Installs a stand-in command in the temporary checkout."""
    path.write_text(f"#!/bin/sh\nset -eu\n{body}\n")
    path.chmod(0o755)


@pytest.fixture(name="checkout")
def _checkout(tmp_path: pathlib.Path) -> pathlib.Path:
    """Builds a checkout whose commands record calls instead of running tests.

    Returns:
        The root of the temporary checkout.
    """
    shutil.copytree(_ROOT / "scripts", tmp_path / "scripts")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "backend/.venv/bin").mkdir(parents=True)
    _command(tmp_path / "backend/.venv/bin/python", "echo /python")
    for name in ("npm", "git", "curl"):
        _command(tmp_path / name, "exit 0")
    _command(
        tmp_path / "docker",
        """
echo "$@" >>"$ROOT/docker.log"
case "$1" in
  pull) exit "${PULL_STATUS:-0}" ;;
  run)
    if [ "$3" = -d ]; then echo dex-id; exit 0; fi
    printf '%s\\n' "$@" >"$ROOT/args"
    exit 17 ;;
esac""",
    )
    modules = tmp_path / "tests/e2e/node_modules"
    (modules / ".bin").mkdir(parents=True)
    _command(modules / ".bin/playwright", 'echo "$@" >"$ROOT/native"')
    (modules / "@playwright/test").mkdir(parents=True)
    lock = json.loads((_ROOT / "tests/e2e/package-lock.json").read_text())
    package = lock["packages"]["node_modules/@playwright/test"]
    (modules / "@playwright/test/package.json").write_text(json.dumps(package))
    return tmp_path


def _run(
    root: pathlib.Path, script: str, *args: str, **env: str
) -> subprocess.CompletedProcess[str]:
    """Runs one suite with only the requested options.

    Returns:
        The exit status and output.
    """
    return subprocess.run(
        [root / "scripts" / script, *args],
        env={
            "PATH": str(root) + os.pathsep + os.environ["PATH"],
            "ROOT": str(root),
            "TMPDIR": str(root),
            **env,
        },
        text=True,
        capture_output=True,
        check=False,
        timeout=20,
    )


def test_failed_pull_stops_before_tests(checkout: pathlib.Path) -> None:
    """Three failed pulls stop either suite."""
    result = _run(
        checkout,
        "ci/playwright.sh",
        "pull",
        PLAYWRIGHT_IN_DOCKER="1",
        PULL_STATUS="1",
    )
    assert result.returncode != 0
    calls = (checkout / "docker.log").read_text()
    assert calls.count("pull mcr.microsoft.com/playwright:") == 3
    assert "playwright test" not in calls
    assert not (checkout / "native").exists()


def test_version_drift_stops_before_pull(checkout: pathlib.Path) -> None:
    """A stale image needs a new tag and digest."""
    package = checkout / "tests/e2e/node_modules/@playwright/test/package.json"
    package.write_text('{"version":"99.0.0"}')
    result = _run(
        checkout, "ci/playwright.sh", "pull", PLAYWRIGHT_IN_DOCKER="1"
    )
    assert result.returncode != 0
    assert "99.0.0" in result.stderr and "digest" in result.stderr
    assert not (checkout / "docker.log").exists()


@pytest.mark.parametrize("suite", ["browser", "sign-in"])
def test_image_run(checkout: pathlib.Path, suite: str) -> None:
    """Passes options to the pulled image and cleans up Dex on failure."""
    setup = _run(checkout, "ci/playwright.sh", "pull", PLAYWRIGHT_IN_DOCKER="1")
    assert setup.returncode == 0
    result = _run(
        checkout,
        f"test-{suite}.sh",
        "--grep",
        "two words",
        PLAYWRIGHT_IN_DOCKER="1",
    )
    assert result.returncode == 17
    calls = (checkout / "docker.log").read_text().splitlines()
    image = "mcr.microsoft.com/playwright:"
    pull = calls[0]
    assert pull.startswith(f"pull {image}")
    args = (checkout / "args").read_text().splitlines()
    run = " ".join(args)
    assert "@sha256:" in pull and "--pull never" in run
    assert pull.removeprefix("pull ") in args
    assert args[-2:] == ["--grep", "two words"]
    assert ("-e DOCGEN_TEST_SIGN_IN" in run) == (suite == "sign-in")
    if suite == "sign-in":
        assert calls[-1] == "stop dex-id"
        assert not list(checkout.glob("tmp.*"))


def test_browser_cache_permissions(checkout: pathlib.Path) -> None:
    """The runner can write temporary caches under the read-only frontend."""
    result = _run(checkout, "test-browser.sh", PLAYWRIGHT_IN_DOCKER="1")
    assert result.returncode == 17
    args = (checkout / "args").read_text().splitlines()
    frontend = checkout / "frontend"
    assert f"{frontend}:{frontend}:ro" in args
    assert f"{os.getuid()}:{os.getgid()}" == args[args.index("--user") + 1]
    mounts = {args[i + 1] for i, arg in enumerate(args) if arg == "--tmpfs"}
    assert mounts == {
        f"{frontend}/node_modules/.vite:mode=1777",
        f"{frontend}/node_modules/.vite-temp:mode=1777",
        f"{frontend}/.tanstack:mode=1777",
    }


def test_local_defaults(checkout: pathlib.Path) -> None:
    """Local runs keep Chromium and the development project."""
    result = _run(checkout, "test-browser.sh")
    assert result.returncode == 0
    assert not (checkout / "docker.log").exists()
    assert (checkout / "native").read_text().split() == [
        "test",
        "--project=chromium",
        "--project=development",
    ]
