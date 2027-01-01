"""Reports enforced cgroup v2 limits and usage for one service."""

import pathlib

_group = pathlib.Path("/sys/fs/cgroup")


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
