#!/bin/bash
# Rolls the app and converter back and forward on a disposable library.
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

# Run a pinned pair and carry the verified records into the next phase.
phase() {
  local name=$1 reader=$2 image=$3 pictures=$4
  echo "$name app $reader converter $image thumbnails $pictures"
  app=$("${SEALED[@]}" --memory=10g --memory-swap=10g --pids-limit=128 \
    -e DOCGEN_CONVERTER_FOLDERS=/run/converter-1 \
    -v "$library:/data" -v "$socket:/run/converter-1" \
    -v "$PWD/tests/container:/checks:ro" "$reader")
  converter=$("${SEALED[@]}" --memory=1g --memory-swap=1g \
    --pids-limit=64 --cpus=2 \
    --tmpfs /tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777 \
    -v "$socket:/run/converter:ro" "$image")
  records=$(timeout 180 docker exec -i -e PYTHONPATH=/checks "$app" \
    python - "$name" "$mode" "$pictures" "$records" \
    <tests/container/thumbnails/rollback.py)
  echo "$name verified ID, original SHA-256 and preview SHA-256" \
    "after restore and downloads"
  echo "$records"
  docker stop -t 70 "$app"
  docker stop "$converter"
  docker rm "$app" "$converter"
  app=
  converter=
}

# Keep the detached synthetic gallery private until this container exits.
detach() {
  docker run -i --rm --network=none --read-only --cap-drop=ALL \
    --security-opt=no-new-privileges -v "$library:/data" \
    --tmpfs /private:rw,noexec,nosuid,nodev,size=128m,mode=0700,uid=10001 \
    "$1" python - <tests/container/thumbnails/detach.py
}

# Return the immutable image ID for this native runner.
pin() {
  local image
  image=$(docker image inspect "$1" -f '{{.Id}}')
  if [[ $(docker image inspect "$image" -f '{{.Architecture}}') != "$arch" ]]; then
    exit 1
  fi
  echo "$image"
}

# Exercise package changes and full pair changes on separate libraries.
main() {
  local reader prior draw records='' baseline old current packages
  local tag=${1:?expected native build tag}
  local arch=${2:?expected native architecture}
  local mode=${3:?expected packages or matched}
  trap cleanup EXIT
  library=$(docker volume create)
  socket=$(docker volume create)
  reader=$(pin "$tag-reader")
  draw=$(pin "$tag-draw")
  packages=$(pin "$tag-prior")
  case "$mode" in
    packages)
      baseline=$reader
      prior=$packages
      old=skip
      current=skip
      ;;
    matched)
      baseline=$(pin "$tag-old-app")
      prior=$(pin "$tag-old-converter")
      test "$baseline" != "$reader"
      test "$prior" != "$packages"
      old=absent
      current=png
      ;;
    *) exit 1 ;;
  esac
  test "$prior" != "$draw"

  phase baseline "$baseline" "$prior" "$old"
  phase upgrade "$reader" "$draw" "$current"
  if [[ $mode == matched ]]; then detach "$reader"; fi
  phase rollback "$baseline" "$prior" "$old"
  phase reupgrade "$reader" "$draw" "$current"
}

main "$@"
