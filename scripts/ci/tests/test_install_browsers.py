"""Checks Playwright's package retries through the browser installer."""

import os
import pathlib
import subprocess

import pytest

_AZURE = "http://azure.archive.ubuntu.com/ubuntu/"
_ARCHIVE = "https://archive.ubuntu.com/ubuntu"
_SOURCE = (
    f"Types: deb\nURIs: {_AZURE}\nSuites: noble noble-updates\n"
    "Components: main universe\nSigned-By: /usr/share/keyrings/ubuntu.gpg\n"
)
_BROWSERS = "playwright install --only-shell chromium firefox"
_PACKAGES = "install-deps chromium firefox"


def _command(path: pathlib.Path, body: str) -> None:
    """Installs a stand-in command."""
    path.write_text(f"#!/bin/sh\nset -eu\n{body}\n")
    path.chmod(0o755)


@pytest.fixture(name="runner")
def _runner(tmp_path: pathlib.Path) -> pathlib.Path:
    """Builds a runner with fake host files and no real package operations.

    Returns:
        The directory where the stand-ins record their calls.
    """
    scripts = tmp_path / "scripts" / "ci"
    scripts.mkdir(parents=True)
    for name in ("install-browsers.sh", "download.sh", "retry_ubuntu.py"):
        script = pathlib.Path(__file__).resolve().parents[1] / name
        if script.exists():
            code = (
                script.read_text()
                .replace("/etc/apt/sources.list.d", str(tmp_path / "parts"))
                .replace("/etc/os-release", str(tmp_path / "release"))
            )
            target = scripts / script.name
            target.write_text(code)
            target.chmod(0o755)
    (tmp_path / "release").write_text('ID=ubuntu\nVERSION_ID="24.04"\n')
    parts = tmp_path / "parts"
    parts.mkdir()
    (parts / "ubuntu.sources").write_text(_SOURCE)
    (parts / "extra.list").write_text("# extra\n")
    _command(tmp_path / "sudo", 'exec "$@"')
    _command(tmp_path / "id", "echo 0")
    _command(
        tmp_path / "systemd-run",
        """
echo "$*" >> "$RUN/units"
while [ "${1#--}" != "$1" ]; do
  case "$1" in --setenv=*) export "${1#--setenv=}" ;; esac
  shift
done
exec "$@"
""",
    )
    _command(tmp_path / "dpkg", 'echo "$* ${APT_CONFIG:-host}" >> "$RUN/log"')
    _command(tmp_path / "npx", 'echo "$* ${APT_CONFIG:-host}" >> "$RUN/log"')
    binaries = tmp_path / "tests/e2e/node_modules/.bin"
    binaries.mkdir(parents=True)
    _command(
        binaries / "playwright",
        r"""
if [ -z "${APT_CONFIG:-}" ]; then
  echo "$* host" >> "$RUN/log"
  if [ -f "$RUN/healthy" ]; then exit 0; fi
  sleep 0.1
  exit 124
fi
echo "$* archive" >> "$RUN/log"
echo "$APT_CONFIG" >> "$RUN/configs"
cp "$APT_CONFIG" "$RUN/config"
parts=$(sed -n 's/^Dir::Etc::sourceparts "\(.*\)";$/\1/p' "$APT_CONFIG")
cp "$parts/ubuntu.sources" "$RUN/copied"
cmp "$parts/extra.list" "$RUN/parts/extra.list"
grep -q 'https://archive.ubuntu.com/ubuntu' "$RUN/copied"
test ! -f "$RUN/outage"
""",
    )
    return tmp_path


def _install(
    runner: pathlib.Path,
    *,
    actions: str = "true",
    options: tuple[str, ...] = ("--system-packages",),
) -> subprocess.CompletedProcess[str]:
    """Runs the public installer with a simulated root unit.

    Returns:
        The installer exit status and output.
    """
    return subprocess.run(
        [
            str(runner / "scripts/ci/install-browsers.sh"),
            *options,
            "chromium",
            "firefox",
        ],
        env={
            "PATH": os.pathsep.join((str(runner), os.environ["PATH"])),
            "RUN": str(runner),
            "GITHUB_ACTIONS": actions,
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )


def test_slow_mirror(runner: pathlib.Path) -> None:
    """Checks that the second attempt uses the archive and then downloads."""
    result = _install(runner)
    assert result.returncode == 0, result
    assert (runner / "log").read_text().splitlines() == [
        f"{_PACKAGES} host",
        "--configure -a host",
        f"{_PACKAGES} archive",
        f"{_BROWSERS} host",
    ]
    assert (runner / "copied").read_text() == _SOURCE.replace(_AZURE, _ARCHIVE)
    assert (runner / "parts/ubuntu.sources").read_text() == _SOURCE
    config = pathlib.Path((runner / "configs").read_text().strip())
    assert (runner / "config").read_text() == (
        f'Dir::Etc::sourceparts "{config.parent}/sources";\n'
        f'Dir::State::lists "{config.parent}/lists";\n'
    )
    assert not config.parent.exists()
    assert _ARCHIVE in result.stdout
    assert "Signed-By" not in result.stdout
    assert all(
        "--property=RuntimeMaxSec=180" in line
        for line in (runner / "units").read_text().splitlines()
    )


def test_persistent_failure(runner: pathlib.Path) -> None:
    """Checks recovery and terminal failure on a runner without sources."""
    (runner / "parts/ubuntu.sources").unlink()
    result = _install(runner)
    assert result.returncode == 1
    assert "::error::Could not download the system packages" in result.stdout
    assert (runner / "log").read_text().splitlines() == [
        f"{_PACKAGES} host",
        "--configure -a host",
    ] * 3


def test_both_retries_fail(runner: pathlib.Path) -> None:
    """Checks that each failed retry has its own settings and cleanup."""
    (runner / "outage").touch()
    result = _install(runner)
    assert result.returncode == 1
    assert "::error::Could not download the system packages" in result.stdout
    assert (runner / "log").read_text().splitlines() == [
        f"{_PACKAGES} host",
        "--configure -a host",
        f"{_PACKAGES} archive",
        "--configure -a host",
        f"{_PACKAGES} archive",
        "--configure -a host",
    ]
    configs = (runner / "configs").read_text().splitlines()
    assert len(set(configs)) == 2
    for config in configs:
        assert not pathlib.Path(config).parent.exists()


def test_first_success(runner: pathlib.Path) -> None:
    """Checks that a working host never switches mirrors."""
    (runner / "healthy").touch()
    assert _install(runner).returncode == 0
    assert (runner / "log").read_text().splitlines() == [
        f"{_PACKAGES} host",
        f"{_BROWSERS} host",
    ]


def test_browsers_only(runner: pathlib.Path) -> None:
    """Checks the browser download without any package step."""
    assert _install(runner, options=()).returncode == 0
    assert (runner / "log").read_text().splitlines() == [f"{_BROWSERS} host"]


@pytest.mark.parametrize("case", ["local", "older", "unknown", "other"])
def test_unchanged_retries(runner: pathlib.Path, case: str) -> None:
    """Checks the boundaries of the Ubuntu runner and URI match."""
    sources = runner / "parts/ubuntu.sources"
    if case == "older":
        (runner / "release").write_text('ID=ubuntu\nVERSION_ID="22.04"\n')
    if case == "unknown":
        sources.write_text(f"deb {_AZURE} noble main\n# URIs: {_AZURE}\n")
    if case == "other":
        sources.write_text(
            f"URIs: {_AZURE}extra http://x.azure.archive.ubuntu.com/ubuntu\n"
            f"URIs: https://azure.archive.ubuntu.com.example/ubuntu\n"
            f"X-Note: {_AZURE}\n"
        )
    result = _install(runner, actions="false" if case == "local" else "true")
    assert result.returncode == 1
    assert (runner / "log").read_text().splitlines() == [
        f"{_PACKAGES} host",
        "--configure -a host",
    ] * 3


def test_multiple_sources(runner: pathlib.Path) -> None:
    """Checks exact replacements among multiple URIs and stanzas."""
    sources = runner / "parts/ubuntu.sources"
    https = "https://azure.archive.ubuntu.com/ubuntu"
    extra = f"URIs: https://other.example/ubuntu\t{https} {_AZURE}extra\n"
    original = f"{_SOURCE}\n{extra}Signed-By: /custom.gpg\n"
    sources.write_text(original)
    assert _install(runner).returncode == 0
    assert sources.read_text() == original
    assert (runner / "copied").read_text() == original.replace(
        _AZURE, _ARCHIVE, 1
    ).replace(https, _ARCHIVE)


def test_copy_failure(runner: pathlib.Path) -> None:
    """Checks that incomplete copies cannot reach the installer."""
    (runner / "parts/broken.list").symlink_to("missing")
    result = _install(runner)
    assert result.returncode == 1
    assert (runner / "log").read_text().splitlines() == [
        f"{_PACKAGES} host",
        *(["--configure -a host"] * 3),
    ]
