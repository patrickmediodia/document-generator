#!/bin/bash
# Installs only the locked Debian archives, without network access.
set -euo pipefail
cd /lock

echo "$DIGEST  manifest" | sha256sum -c -
sha256sum --quiet -c manifest

mkdir -p /var/lib/apt/lists/partial /var/cache/apt/archives/partial
cp lists/* /var/lib/apt/lists/
cp "$SET"/*.deb /var/cache/apt/archives/
if [[ $SET == draw ]]; then
  set -- "$@" libreoffice-draw-nogui
fi
apt-get install -y --no-install-recommends --no-download "$@"
rm -rf /var/lib/apt/lists/*
