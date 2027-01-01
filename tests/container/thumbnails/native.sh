#!/bin/bash
# Compares Writer with and without Draw on a disposable native runner.
set -euo pipefail
readonly CHECKS=tests/container/thumbnails
readonly RECIPE=docker/converter.Dockerfile
readonly TAG="local-writer-$$"
readonly TIMEOUT_SECONDS=150
readonly RUN=(docker run -i --rm --read-only --network=none --cap-drop=ALL
  --security-opt=no-new-privileges --memory=1g --memory-swap=1g --cpus=2
  --pids-limit=64 -v "$PWD/tests/container:/checks:ro" -e PYTHONPATH=/checks
  --tmpfs "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777")

# Only PID 1 in the disposable converter may load process cleanup.
readonly EXPORT='
import os
import sys

if os.getpid() != 1 or os.getuid() != 10001:
    sys.exit("Expected process 1 of the disposable converter.")

from converter_service import conversion
from converter_service import ending
from converter_service import leftovers
from converter_service import messages
from converter_service import own_settings
from converter_service import privacy
from converter_service import result
from thumbnails import export

privacy.forbid_reading()
writer = export.Writer(
    work=conversion.WORK,
    prepare=conversion._prepare,
    start=conversion._start,
    has_spoken=messages.has_spoken,
    expect_stop=messages.expect_stop,
    end_all_others=ending.end_all_others,
    read_settings=own_settings.read,
    read_pdf=lambda: result.read(conversion.RESULT),
    read_png=lambda: result.read(conversion.PICTURE, picture=True),
    empty=leftovers.empty,
)
export.main(writer)
'

# Capture both package sets from the base image in lock. Set digest and
# print the generated Dockerfile so both offline builds can be reproduced.
prepare_builds() {
  local base=$1
  local -a packages
  mkdir "$lock"
  mapfile -t packages < <(awk '
    /^        (fonts-|libreoffice-)/ {
      for (i = 1; i < NF; i++)
        if ($i != "libreoffice-draw-nogui") print $i
    }
  ' "$RECIPE")
  grep -qw libreoffice-draw-nogui "$RECIPE"
  test "${#packages[@]}" = 8
  docker run --rm -i "$base" bash -s -- "${packages[@]}" <"$CHECKS/acquire.sh" \
    | tar -C "$lock" -xf -
  digest=$(sha256sum "$lock/manifest" | cut -d' ' -f1)
  echo "Lock $digest"
  cp "$CHECKS/install.sh" "$lock/"
  dpkg-deb --fsys-tarfile "$lock"/draw/libreoffice-common_*.deb \
    | tar -xOf - ./usr/share/doc/libreoffice-common/changelog.Debian.gz \
    | gzip -dc | sed -n '1,45p'
  {
    sed '/^ENV PACKAGES_UPDATED/q' "$RECIPE"
    echo 'ARG DIGEST'
    echo 'ARG SET'
    echo "RUN --mount=from=locked,target=/lock bash /lock/install.sh" \
      "${packages[*]}"
    sed -n '/^# A new profile/,$p' "$RECIPE"
  } >"$work/Dockerfile"
  cat "$work/Dockerfile"
}

# Build the requested variant from work using the original lock and digest.
build() {
  local variant=$1 context=${2:-.} image=${3:-$1}
  docker build --no-cache --network=none --progress=plain \
    --build-context "locked=$lock" --build-arg "DIGEST=$digest" \
    --build-arg "SET=$variant" -f "$work/Dockerfile" -t "$TAG-$image" "$context"
}

# Build the matching PDF-only pair with the same locked Writer packages.
build_baseline() {
  local revision=763dad3c90f94a571f40e30a876a550ca72f48e5
  local source=$work/baseline repo=.
  echo "Baseline $revision"
  if ! git cat-file -e "$revision^{commit}" 2>/dev/null; then
    repo=$work/history
    git init -q --bare "$repo"
    git -C "$repo" fetch --depth=1 --no-tags \
      https://github.com/patrickmediodia/document-studio.git "$revision"
  fi
  mkdir "$source"
  git -C "$repo" archive "$revision" | tar -xf - -C "$source"
  sed 's/ libreoffice-draw-nogui / /' "$RECIPE" | cmp - "$source/$RECIPE"
  docker build -f "$source/docker/app.Dockerfile" -t "$TAG-old-app" "$source"
  build prior "$source" old-converter
}

# An unrelated build failure cannot prove that the hash check ran.
reject() {
  if build draw >"$work/rejection" 2>&1; then
    exit 1
  fi
  grep -F 'libreoffice-draw-nogui_' "$work/rejection" | grep -F 'FAILED'
  echo "Rejected $1 Draw"
}

# Keep the original archive outside lock until all three builds fail.
check_archive_failures() {
  local archives=("$lock"/draw/libreoffice-draw-nogui_*.deb)
  local draw=${archives[0]}
  mv "$draw" "$work/saved"
  reject missing
  cp "$work/saved" "$draw"
  printf x >>"$draw"
  reject modified
  cp "$lock"/draw/libreoffice-writer-nogui_*.deb "$draw"
  reject substituted
  mv "$work/saved" "$draw"
}

# Only compare mode writes pairs to stdout. Keep measurements on stderr.
measure() {
  local variant=$1 mode=$2
  echo "Measure $variant: $mode" >&2
  timeout "$TIMEOUT_SECONDS" "${RUN[@]}" "$TAG-reader" python -c \
    "$(cat "$CHECKS/fixtures.py")" \
    | timeout "$TIMEOUT_SECONDS" "${RUN[@]}" "$TAG-$variant" python -u -c \
      "$EXPORT" "$variant" "$mode"
}

# Verify the variant runs on arch. Print the first inventory and save it
# in work for an exact comparison on the second pass.
check_image() {
  local variant=$1 pass=$2
  local image=$TAG-$variant inventory=$work/$variant$pass
  echo "Build $pass $variant"
  build "$variant"
  docker image inspect "$image" --format '{{.Id}} {{.Architecture}} {{.Size}}'
  test "$(docker image inspect "$image" --format '{{.Architecture}}')" = "$arch"
  "${RUN[@]}" "$image" bash -s -- "$variant" \
    <"$CHECKS/inventory.sh" >"$inventory"
  if [[ $pass == 1 ]]; then
    cat "$inventory"
  else
    cmp "$work/${variant}1" "$inventory"
  fi
  measure "$variant" pdf
  measure "$variant" sample
}

# Keep work in scope for the EXIT trap after main returns.
main() {
  local arch=${1:?expected amd64 or arm64}
  local base lock digest pass
  case "$arch:$(uname -m)" in
    amd64:x86_64 | arm64:aarch64) ;;
    *) exit 1 ;;
  esac
  git rev-parse HEAD
  uname -m
  docker version
  base=$(awk '/^FROM python:/ { print $2 }' "$RECIPE")
  echo "$base"
  docker buildx imagetools inspect "$base" --raw | jq -e --arg a "$arch" '
    .manifests[] | select(.platform.os=="linux" and .platform.architecture==$a)'

  work=$(mktemp -d)
  trap 'rm -rf -- "$work"' EXIT
  lock=$work/lock
  prepare_builds "$base"
  docker build -f "$RECIPE" --target test -t "$TAG-test" .
  docker build -f docker/app.Dockerfile -t "$TAG-reader" .
  check_archive_failures

  for pass in 1 2; do
    check_image prior "$pass"
    check_image draw "$pass"
    comm -13 <(grep '^pkg ' "$work/prior$pass" | sort) \
      <(grep '^pkg ' "$work/draw$pass" | sort)
    measure draw compare \
      | timeout "$TIMEOUT_SECONDS" "${RUN[@]}" "$TAG-test" \
        python /checks/thumbnails/compare.py preview
  done
  bash "$CHECKS/rollback.sh" "$TAG" "$arch" packages
  build_baseline
  bash "$CHECKS/rollback.sh" "$TAG" "$arch" matched
}

main "$@"
