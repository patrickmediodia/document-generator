#!/bin/bash
# Acquires both converter package sets from signed APT sources.
set -euo pipefail
# Reserve stdout for the lock archive.
exec 3>&1 >&2

cat /etc/apt/sources.list.d/debian.sources
apt-get -o APT::Update::Error-Mode=any -o Debug::Acquire::gpgv=true update
cd /tmp
mkdir lock
cd lock
mkdir lists
cp /var/lib/apt/lists/*_{InRelease,Packages*} lists/
sha256sum lists/*

for variant in prior draw; do
  mkdir "$variant"
  packages=("$@")
  if [[ $variant == draw ]]; then
    packages+=(libreoffice-draw-nogui)
  fi
  apt=(apt-get -y --no-install-recommends
    -o "Dir::Cache::archives=$PWD/$variant")
  "${apt[@]}" --print-uris install "${packages[@]}" >"$variant/uris"
  grep "^'" "$variant/uris"
  "${apt[@]}" --download-only install "${packages[@]}"
  sha256sum "$variant"/*.deb
done

sha256sum lists/* ./*/*.deb ./*/uris >manifest
tar -cf - lists manifest ./*/*.deb ./*/uris >&3
