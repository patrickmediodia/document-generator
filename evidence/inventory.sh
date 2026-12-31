#!/bin/bash
# Records installed versions, source packages, license records, fonts and limits.
set -euo pipefail
test "$(id -u)" = 10001
cd /sys/fs/cgroup
grep -Fx 1073741824 memory.max
grep -Fx "200000 100000" cpu.max
grep -Fx 64 pids.max
grep -E "^CapEff:[[:space:]]+0+$" /proc/self/status
grep -E "^NoNewPrivs:[[:space:]]+1$" /proc/self/status
grep -E '^CapEff:[[:space:]]+0+$|^NoNewPrivs:[[:space:]]+1$' /proc/self/status
grep -Eq ' / [^ ]+ ro,' /proc/mounts
test "$(ls /sys/class/net)" = lo
dpkg-query -W -f='pkg ${binary:Package} ${Version} ${source:Package} ${source:Version} ${Installed-Size}\n'
sha256sum /usr/share/doc/*/copyright
if command -v fc-list >/dev/null; then fc-list | sort; else find /usr/share/fonts -type f | sort; fi
if [[ $1 == draw ]]; then
  writer=$(dpkg-query -W -f='${Version}' libreoffice-writer-nogui)
  test "$writer" = "$(dpkg-query -W -f='${Version}' libreoffice-draw-nogui)"
  gzip -dc /usr/share/doc/libreoffice-common/changelog.Debian.gz | sed -n '1,45p'
fi
