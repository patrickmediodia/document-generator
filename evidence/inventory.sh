#!/bin/sh
# Records installed packages and linked shared objects from a disposable image.
set -eu
python -VV
python -m pip list --no-cache-dir --disable-pip-version-check
dpkg-query -W
cd /usr/local/lib/python3.14/site-packages
printf '%s  %s\n' "$1" pypdfium2_raw/libpdfium.so | sha256sum -c -
cat pypdfium2_raw/version.json
for file in PIL/*.so pillow.libs/*.so* pypdfium2_raw/libpdfium.so; do
  sha256sum "$file"
  ldd "$file"
done
python -m PIL
