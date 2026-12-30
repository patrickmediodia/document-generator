"""Runs a package retry with temporary Ubuntu archive sources and indexes."""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


def main(command: list[str]) -> int:
    """Keeps the temporary files alive until the timed unit stops.

    Returns:
        The exit status of systemd-run.
    """
    parts = pathlib.Path("/etc/apt/sources.list.d")
    try:
        original = (parts / "ubuntu.sources").read_bytes()
    except FileNotFoundError:
        return subprocess.run(command, check=False).returncode
    archive = "https://archive.ubuntu.com/ubuntu"
    updated = re.sub(
        rb"^URIs:.*$",
        lambda line: re.sub(
            rb"(?<!\S)https?://azure\.archive\.ubuntu\.com/ubuntu/?(?!\S)",
            archive.encode(),
            line[0],
        ),
        original,
        flags=re.MULTILINE,
    )
    if original == updated:
        return subprocess.run(command, check=False).returncode

    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        # APT's sandbox user must be able to reach lists/partial.
        root.chmod(0o711)
        sources = shutil.copytree(parts, root / "sources")
        (sources / "ubuntu.sources").write_bytes(updated)
        lists = root / "lists"
        lists.mkdir()
        config = root / "apt.conf"
        config.write_text(
            f'Dir::Etc::sourceparts "{sources}";\n'
            f'Dir::State::lists "{lists}";\n'
        )
        command.insert(1, f"--setenv=APT_CONFIG={config}")
        print(f"Retrying system packages with {archive}", flush=True)
        return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
