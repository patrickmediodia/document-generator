#!/bin/bash
# Compares Writer with and without Draw on a disposable native runner.
set -euo pipefail
arch=${1:?expected amd64 or arm64}
case "$arch:$(uname -m)" in
  amd64:x86_64 | arm64:aarch64) ;;
  *) exit 1 ;;
esac
git rev-parse HEAD
uname -m
docker version
checks=tests/container/thumbnails
recipe=docker/converter.Dockerfile
base=$(awk '/^FROM python:/ { print $2 }' "$recipe")
echo "$base"
docker buildx imagetools inspect "$base" --raw | jq -e --arg a "$arch" \
  '.manifests[] | select(.platform.os=="linux" and .platform.architecture==$a)'
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
lock=$work/lock
mkdir "$lock"
mapfile -t packages < <(awk '/^        (fonts-|libreoffice-)/ {for(i=1;i<NF;i++)print $i}' "$recipe")
test "${#packages[@]}" = 8
docker run --rm -i "$base" bash -s -- "${packages[@]}" <"$checks"/acquire.sh | tar -C "$lock" -xf -
digest=$(sha256sum "$lock/manifest" | cut -d' ' -f1)
echo "Lock $digest"
cp "$checks"/install.sh "$lock/"
dpkg-deb --fsys-tarfile "$lock"/draw/libreoffice-common_*.deb \
  | tar -xOf - ./usr/share/doc/libreoffice-common/changelog.Debian.gz \
  | gzip -dc | sed -n '1,45p'
{
  sed '/^ENV PACKAGES_UPDATED/q' "$recipe"
  echo 'ARG DIGEST'
  echo 'ARG SET'
  echo "RUN --mount=from=locked,target=/lock bash /lock/install.sh ${packages[*]}"
  sed -n '/^# A new profile/,$p' "$recipe"
} >"$work/Dockerfile"
cat "$work/Dockerfile"
tag="local-writer-$$"
run=(docker run -i --rm --read-only --network=none --cap-drop=ALL
  --security-opt=no-new-privileges --memory=1g --memory-swap=1g --cpus=2
  --pids-limit=64 -v "$PWD/tests/container:/checks:ro" -e PYTHONPATH=/checks --tmpfs "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777")

# Apply one package choice to the existing converter recipe.
build() {
  docker build --no-cache --network=none --progress=plain --build-context "locked=$lock" \
    --build-arg "DIGEST=$digest" --build-arg "SET=$1" -f "$work/Dockerfile" -t "$tag-$1" .
}

# Check the hash gate inside the actual failed build.
reject() {
  if build draw >"$work/rejection" 2>&1; then exit 1; fi
  grep -F 'libreoffice-draw-nogui_' "$work/rejection" | grep -F 'FAILED'
  echo "Rejected $1 Draw"
}

# Keep the synthetic blanks and both exports in pipes.
measure() {
  echo "Measure $1: $2" >&2
  timeout 150 "${run[@]}" "$tag-reader" python -c "$(cat "$checks/blank.py")" "$(cat "$checks/sizing.py")" \
    | timeout 150 "${run[@]}" "$tag-$1" python -u -c "$(cat "$checks/export.py")" "$1" "$2"
}

docker build -f "$recipe" --target test -t "$tag-test" .
docker build -f docker/app.Dockerfile -t "$tag-reader" .
archive=("$lock"/draw/libreoffice-draw-nogui_*.deb)
mv "${archive[0]}" "$work/saved"
reject missing
cp "$work/saved" "${archive[0]}"
printf x >>"${archive[0]}"
reject modified
cp "$lock"/draw/libreoffice-writer-nogui_*.deb "${archive[0]}"
reject substituted
mv "$work/saved" "${archive[0]}"

for pass in 1 2; do
  for variant in prior draw; do
    echo "Build $pass $variant"
    build "$variant"
    image=$tag-$variant
    docker image inspect "$image" --format '{{.Id}} {{.Architecture}} {{.Size}}'
    test "$(docker image inspect "$image" --format '{{.Architecture}}')" = "$arch"
    "${run[@]}" "$image" bash -s -- "$variant" <"$checks"/inventory.sh >"$work/$variant$pass"
    if [[ $pass == 1 ]]; then
      cat "$work/$variant$pass"
    else
      cmp "$work/${variant}1" "$work/${variant}2"
    fi
    measure "$variant" pdf
    measure "$variant" sample
  done
  comm -13 <(grep '^pkg ' "$work/prior$pass" | sort) <(grep '^pkg ' "$work/draw$pass" | sort)
  measure draw compare \
    | timeout 150 "${run[@]}" "$tag-test" python /checks/thumbnails/compare.py blank
done
bash "$checks/rollback.sh" "$tag" "$arch"
