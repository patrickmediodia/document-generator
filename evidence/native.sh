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
recipe=docker/converter.Dockerfile
base=$(awk '/^FROM python:/ { print $2 }' "$recipe")
echo "$base"
docker buildx imagetools inspect "$base" --raw | jq -e --arg a "$arch" \
  '.manifests[] | select(.platform.os=="linux" and .platform.architecture==$a)'
work=$(mktemp -d)
lock=$work/lock
mkdir "$lock"
mapfile -t packages < <(awk '/^        (fonts-|libreoffice-)/ {for(i=1;i<NF;i++)print $i}' "$recipe")
test "${#packages[@]}" = 8
docker run --rm -i "$base" bash -s -- "${packages[@]}" <evidence/acquire.sh | tar -C "$lock" -xf -
digest=$(sha256sum "$lock/manifest" | cut -d' ' -f1)
echo "Lock $digest"
cp evidence/install.sh "$lock/"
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
tag="local-182-$$"
run=(docker run -i --rm --read-only --network=none --cap-drop=ALL
  --security-opt=no-new-privileges --memory=1g --memory-swap=1g --cpus=2
  --pids-limit=64 --tmpfs "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777")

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

# Keep synthetic bytes in a pipe between two sealed containers.
measure() {
  timeout 90 "${run[@]}" "$tag-$1" python -u - "$@" <evidence/export.py \
    | "${run[@]}" "$tag-test" python -I -c "$(cat evidence/compare.py)"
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
    "${run[@]}" "$image" bash -s -- "$variant" <evidence/inventory.sh >"$work/$variant$pass"
    if [[ $pass == 1 ]]; then
      cat "$work/$variant$pass"
    else
      cmp "$work/${variant}1" "$work/${variant}2"
    fi
    docker tag "$image" "$tag-pdf"
    measure pdf
    measure "$variant" sample
  done
  comm -13 <(grep '^pkg ' "$work/prior$pass" | sort) <(grep '^pkg ' "$work/draw$pass" | sort)
  measure draw
  timeout 150 "${run[@]}" "$tag-reader" python -c "$(cat evidence/blank.py)" "$(cat evidence/sizing.py)" \
    | timeout 150 "${run[@]}" "$tag-draw" python -u -c "$(cat evidence/export.py)" blank \
    | timeout 150 "${run[@]}" "$tag-test" python -I -c "$(cat evidence/compare.py)" blank
  docker tag "$tag-prior" "$tag-pdf"
  test "$(docker image inspect "$tag-prior" -f '{{.Id}}')" = "$(docker image inspect "$tag-pdf" -f '{{.Id}}')"
  measure pdf
  echo "Restored prior converter and verified PDF exports"
done
bash evidence/rollback.sh "$tag" "$arch"
