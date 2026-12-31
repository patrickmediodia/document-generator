#!/bin/bash
# Rolls the app and converter back and forward on a disposable PDF library.
set -euo pipefail
tag=${1:?expected native build tag}
arch=${2:?expected native architecture}
sealed=(docker run -d --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges)
app=
converter=
socket=
library=

# On failure remove only containers and volumes created by this rehearsal.
cleanup() {
  if [[ -n $app ]]; then docker rm -f "$app"; fi
  if [[ -n $converter ]]; then docker rm -f "$converter"; fi
  if [[ -n $socket ]]; then docker volume rm "$socket"; fi
  if [[ -n $library ]]; then docker volume rm "$library"; fi
}
trap cleanup EXIT
library=$(docker volume create)
socket=$(docker volume create)
reader=$(docker image inspect "$tag-reader" -f '{{.Id}}')
prior=$(docker image inspect "$tag-prior" -f '{{.Id}}')
draw=$(docker image inspect "$tag-draw" -f '{{.Id}}')
test "$prior" != "$draw"
test "$(docker image inspect "$reader" -f '{{.Architecture}}')" = "$arch"
records=

# Finish each request before stopping either service.
phase() {
  echo "$1 app $reader converter $2"
  app=$("${sealed[@]}" --memory=10g --memory-swap=10g --pids-limit=128 \
    -e DOCGEN_CONVERTER_FOLDERS=/run/converter-1 \
    -v "$library:/data" -v "$socket:/run/converter-1" \
    -v "$PWD/tests/container:/checks:ro" "$reader")
  converter=$("${sealed[@]}" --memory=1g --memory-swap=1g --pids-limit=64 --cpus=2 \
    --tmpfs /tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777 \
    -v "$socket:/run/converter:ro" "$2")
  records=$(timeout 180 docker exec -i -e PYTHONPATH=/checks "$app" \
    python - "$1" "$records" <tests/container/thumbnails/rollback.py)
  echo "$1 verified ID, original SHA-256 and blank PDF SHA-256 after restore and downloads"
  echo "$records"
  docker stop -t 70 "$app"
  docker stop "$converter"
  docker rm "$app" "$converter"
  app=
  converter=
}

phase baseline "$prior"
phase upgrade "$draw"
phase rollback "$prior"
phase reupgrade "$draw"
