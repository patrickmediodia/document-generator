"""Reports the cgroup v2 limits and usage of one container, from outside."""

import pathlib
import sys

_process = sys.argv[1]
_line = pathlib.Path(f"/proc/{_process}/cgroup").read_text(encoding="utf-8")
_group = pathlib.Path("/sys/fs/cgroup") / _line.strip().partition("::/")[2]


def _counter(name: str, key: str) -> str:
    rows = (_group / name).read_text().splitlines()
    return dict(row.split() for row in rows)[key]


for filename in (
    "memory.max",
    "memory.swap.max",
    "memory.peak",
    "pids.max",
    "pids.peak",
):
    print(filename, (_group / filename).read_text().strip())
print("oom_kill", _counter("memory.events", "oom_kill"))
print("pid_denials", _counter("pids.events", "max"))
print("cpu_us", _counter("cpu.stat", "usage_usec"))
