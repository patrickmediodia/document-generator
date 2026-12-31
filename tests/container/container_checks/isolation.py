"""Checks what the running container can reach and can be reached from."""

import json
import pathlib
import re
import socket

from container_checks import api
from container_checks import failures
from container_checks import stack

SOCKET_FOLDERS = tuple(f"/run/converter-{number}" for number in range(1, 5))
# What the app keeps on disk, then places that a runtime provides in memory.
# Podman adds /tmp, /var/tmp and /run.
_ON_DISK = tuple(map(pathlib.PurePosixPath, ("/data", *SOCKET_FOLDERS)))
_IN_MEMORY = (
    *(pathlib.PurePosixPath("/", name) for name in ("run", "tmp", "var/tmp")),
    *(pathlib.PurePosixPath("/dev", name) for name in ("mqueue", "shm")),
)
_MEMORY_BYTES = 10 * 1024 * 1024 * 1024
_MOST_PROCESSES = 128


def _other_address() -> str:
    """Finds the address at which other computers would reach this one.

    Returns:
        The address. No packet is sent to find it.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))
        address: str = probe.getsockname()[0]
        return address


def _refuses(address: str, port: int) -> bool:
    try:
        with socket.create_connection((address, port), timeout=5):
            return False
    except OSError:
        return True


def _published_locally(app: stack.Stack) -> None:
    address = _other_address()
    failures.require(
        not address.startswith("127."), "this computer has no other address"
    )
    status = api.request(app.port, "GET", "/api/health")[0]
    failures.require(status == 200, f"127.0.0.1 answered {status}")
    failures.require(
        _refuses(address, app.port), "the app answers at another address"
    )
    failures.report("AC-005", "answers at 127.0.0.1, refused elsewhere")


def _part(described: dict[str, object], name: str) -> dict[str, object]:
    """Reads one section of what the runtime says about a container.

    Returns:
        The section.

    Raises:
        failures.CheckError: There is none.
    """
    section = described.get(name)
    if not isinstance(section, dict):
        raise failures.CheckError(f"docker inspect has no {name}")
    return section


def _set_up(app: stack.Stack) -> None:
    """Checks the limits and mounts that the runtime gave the container."""
    described = app.inspect()
    host = _part(described, "HostConfig")
    expected = {
        "Privileged": False,
        "ReadonlyRootfs": True,
        "Memory": _MEMORY_BYTES,
        "MemorySwap": _MEMORY_BYTES,
        "PidsLimit": _MOST_PROCESSES,
    }
    for key, value in expected.items():
        failures.require(
            host.get(key) == value, f"{key} is {host.get(key)}, not {value}"
        )
    mounts = described.get("Mounts")
    failures.require(
        isinstance(mounts, list)
        and sorted(m.get("Destination") for m in mounts)
        == sorted(map(str, _ON_DISK)),
        f"other mounts than the data and the sockets: {mounts}",
    )
    policy = host.get("RestartPolicy")
    failures.require(
        isinstance(policy, dict) and policy.get("Name") == "unless-stopped",
        f"the app does not start again with the runtime: {policy}",
    )
    failures.report("AC-010", "restart policy is unless-stopped")


def _findings(app: stack.Stack, program: str, *arguments: str) -> list[str]:
    """Runs a program that lists what is wrong inside the container.

    Returns:
        Its list.

    Raises:
        failures.CheckError: It answered in another shape.
    """
    answer: object = json.loads(app.python(program, *arguments))
    if not isinstance(answer, list):
        raise failures.CheckError(f"{program} did not answer with a list")
    return [str(item) for item in answer]


def _inside(app: stack.Stack) -> None:
    for criterion, program, what in (
        ("AC-006", "privileges.py", "not root, no privileges to gain"),
        (
            "AC-006",
            "writable.py",
            "writes only to the data, the socket folders and memory",
        ),
        ("AC-007", "check_limits.py", "the limits of a check hold"),
        ("AC-012", "tools.py", "no compiler, npm, uv or pip"),
    ):
        places = map(str, (*_ON_DISK, *_IN_MEMORY))
        found = _findings(app, program, str(len(_ON_DISK)), *places)
        failures.require(not found, f"{program}: {found[:20]}")
        failures.report(criterion, what)


def _bases_pinned(app: stack.Stack) -> None:
    dockerfile = (app.source / "docker/app.Dockerfile").read_text()
    stages = re.findall(r"^FROM\s+\S+\s+AS\s+(\S+)", dockerfile, re.MULTILINE)
    images = re.findall(r"^FROM\s+(\S+)", dockerfile, re.MULTILINE)
    images += re.findall(r"--from=(\S+)", dockerfile)
    loose = [
        image
        for image in images
        if image not in stages and "@sha256:" not in image
    ]
    failures.require(images and not loose, f"not pinned by digest: {loose}")
    failures.report("AC-012", "every base image is pinned by digest")


def check(app: stack.Stack) -> None:
    """Checks the running app's address, set-up, privileges and contents."""
    _published_locally(app)
    _set_up(app)
    _inside(app)
    _bases_pinned(app)
