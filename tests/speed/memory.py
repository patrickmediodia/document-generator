"""Watches how much memory containers use while something else is measured."""

import contextlib
import pathlib
import re
import threading
from typing import Self

from container_checks import stack

_GROUPS = pathlib.Path("/sys/fs/cgroup")
_BETWEEN_LOOKS_SECONDS = 0.1
_PROGRAMS = re.compile(r"^anon (\d+)$", re.MULTILINE)
_ENDED = re.compile(r"^oom_kill (\d+)$", re.MULTILINE)


def _group(app: stack.Stack, service: str) -> pathlib.Path:
    """Finds where Linux counts what a service uses.

    Returns:
        The folder of its container's control group.

    Raises:
        TypeError: The runtime described the container in another shape.
    """
    state = app.inspect(service).get("State")
    if not isinstance(state, dict):
        raise TypeError(f"{service} has no state")
    process = state["Pid"]
    line = pathlib.Path(f"/proc/{process}/cgroup").read_text(encoding="utf-8")
    return _GROUPS / line.strip().partition("::/")[2]


class Watch:
    """Notes the most memory that programs use, until its block ends.

    Files that Linux keeps in spare memory do not count, as it gives them up.
    """

    def __init__(self, app: stack.Stack, services: tuple[str, ...]) -> None:
        """Sets which containers are watched."""
        self._groups = {service: _group(app, service) for service in services}
        self._most = dict.fromkeys(services, 0)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._look)

    def _look(self) -> None:
        while not self._stop.wait(_BETWEEN_LOOKS_SECONDS):
            for service, group in self._groups.items():
                # A container that restarts has no numbers for a moment.
                with contextlib.suppress(OSError):
                    now = _PROGRAMS.search(
                        (group / "memory.stat").read_text(encoding="utf-8")
                    )
                    used = int(now[1]) if now else 0
                    self._most[service] = max(self._most[service], used)

    def __enter__(self) -> Self:
        """Starts to look.

        Returns:
            Itself.
        """
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        """Stops, and prints what was seen."""
        self._stop.set()
        self._thread.join()
        print("\nMost memory of the programs")
        for service, group in self._groups.items():
            events = (group / "memory.events").read_text(encoding="utf-8")
            ended = _ENDED.search(events)
            print(
                f"  {service:<12} {self._most[service] / 1024**2:5.0f} MB,"
                f" ended for lack of memory: {ended[1] if ended else None}"
            )
