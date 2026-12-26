"""Lists the privileges that this process has or can get."""

import json
import os
import pathlib

found = []
if os.getuid() == 0 or os.getgid() == 0:
    found.append("runs as root")
status = dict(
    line.split(":\t", 1)
    for line in pathlib.Path("/proc/self/status")
    .read_text(encoding="utf-8")
    .splitlines()
    if ":\t" in line
)
found.extend(
    f"{name} {status[name]}"
    for name in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")
    if int(status[name], 16)
)
if status["NoNewPrivs"] != "1":
    found.append("can gain privileges")
if status["Seccomp"] != "2":
    found.append("has no system call filter")
try:
    os.setuid(0)
    found.append("became root")
except PermissionError:
    pass
try:
    # The app's own memory, read by another process of its user.
    with pathlib.Path("/proc/1/mem").open("rb"):
        found.append("can open the app's memory")
except PermissionError:
    pass
print(json.dumps(found))
