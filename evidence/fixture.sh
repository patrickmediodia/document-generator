#!/bin/sh
# Emits the synthetic Writer PDF without retaining a writable volume.
set -eu
export HOME=/tmp
cp -R profile /tmp/profile
chmod -R u+w /tmp/profile
cat >/tmp/two.fodt
/usr/lib/libreoffice/program/soffice.bin \
  -env:UserInstallation=file:///tmp/profile --headless \
  --convert-to pdf --outdir /tmp /tmp/two.fodt >/dev/null
test -s /tmp/two.pdf
cat /tmp/two.pdf
