"""Read cgroup v2 limits and charge peaks from inside each container."""

import os
import pathlib
import sys


def read(name: str) -> str:
    return (pathlib.Path("/sys/fs/cgroup") / name).read_text().strip()


assert os.getuid() == 10001
app = sys.argv[1] == "app"
metrics = {
    name: read(name)
    for name in (
        "memory.max",
        "memory.swap.max",
        "memory.peak",
        "pids.max",
        "pids.current",
        "cpu.max",
        "cpu.weight",
    )
}
if pathlib.Path("/sys/fs/cgroup/pids.peak").is_file():
    metrics["pids.peak"] = read("pids.peak")
print(metrics)
assert int(metrics["memory.max"]) == (5 if app else 1) * 2**30
assert metrics["memory.swap.max"] == "0"
assert int(metrics["memory.peak"]) > 0
assert metrics["pids.max"] == ("128" if app else "64")
if not app:
    quota, period = metrics["cpu.max"].split()
    assert int(quota) == 2 * int(period)
    assert int(metrics["cpu.weight"]) < 100
    assert int(metrics["pids.current"]) == 3
    assert not list(pathlib.Path("/tmp").iterdir())
assert (
    dict(line.split() for line in read("memory.events").splitlines())[
        "oom_kill"
    ]
    == "0"
)
assert (
    dict(line.split() for line in read("pids.events").splitlines())["max"]
    == "0"
)
