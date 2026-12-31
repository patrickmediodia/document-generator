#!/bin/bash
# Rolls the app and converter back and forward on a disposable PDF library.
set -euo pipefail
readonly SEALED=(docker run -d --network=none --read-only --cap-drop=ALL
  --security-opt=no-new-privileges)

# The EXIT trap needs these IDs even after main returns.
app=
converter=
socket=
library=

# Remove any surviving containers before their volumes.
cleanup() {
  if [[ -n $app ]]; then docker rm -f "$app"; fi
  if [[ -n $converter ]]; then docker rm -f "$converter"; fi
  if [[ -n $socket ]]; then docker volume rm "$socket"; fi
  if [[ -n $library ]]; then docker volume rm "$library"; fi
}

# Run the named phase with reader and the given converter image on the
# shared library and socket. Print and carry records into the next phase.
phase() {
  local name=$1 image=$2
  echo "$name app $reader converter $image"
  app=$("${SEALED[@]}" --memory=10g --memory-swap=10g --pids-limit=128 \
    -e DOCGEN_CONVERTER_FOLDERS=/run/converter-1 \
    -v "$library:/data" -v "$socket:/run/converter-1" \
    -v "$PWD/tests/container:/checks:ro" "$reader")
  converter=$("${SEALED[@]}" --memory=1g --memory-swap=1g \
    --pids-limit=64 --cpus=2 \
    --tmpfs /tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777 \
    -v "$socket:/run/converter:ro" "$image")
  records=$(timeout 180 docker exec -i -e PYTHONPATH=/checks "$app" \
    python - "$name" "$records" <tests/container/thumbnails/rollback.py)
  echo "$name verified ID, original SHA-256 and blank PDF SHA-256" \
    "after restore and downloads"
  echo "$records"
  docker stop -t 70 "$app"
  docker stop "$converter"
  docker rm "$app" "$converter"
  app=
  converter=
}

# Pin image IDs once so that rollback uses the exact baseline pair.
main() {
  local reader prior draw records
  local tag=${1:?expected native build tag}
  local arch=${2:?expected native architecture}
  trap cleanup EXIT
  library=$(docker volume create)
  socket=$(docker volume create)
  reader=$(docker image inspect "$tag-reader" -f '{{.Id}}')
  prior=$(docker image inspect "$tag-prior" -f '{{.Id}}')
  draw=$(docker image inspect "$tag-draw" -f '{{.Id}}')
  test "$prior" != "$draw"
  test "$(docker image inspect "$reader" -f '{{.Architecture}}')" = "$arch"
  records=

  phase baseline "$prior"
  phase upgrade "$draw"
  phase rollback "$prior"
  phase reupgrade "$draw"
}

main "$@"
