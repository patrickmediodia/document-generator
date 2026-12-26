"""Prints how often the container's memory limit has ended a process."""

import pathlib

events = pathlib.Path("/sys/fs/cgroup/memory.events").read_text(
    encoding="utf-8"
)
print(dict(line.split() for line in events.splitlines())["oom_kill"])
