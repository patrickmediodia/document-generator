#!/bin/bash
# Rebuilds two native converter stacks and rehearses reverting each local tag.
set -euo pipefail
arch=${1:?expected amd64 or arm64}
case "$arch:$(uname -m)" in
  amd64:x86_64 | arm64:aarch64) ;;
  *) exit 1 ;;
esac
git rev-parse HEAD
uname -m
docker version
base=$(awk '/^FROM python:/ { print $2 }' docker/converter.Dockerfile)
echo "$base"
docker buildx imagetools inspect "$base" --raw | jq -e --arg a "$arch" \
  '.manifests[] | select(.platform.os=="linux" and .platform.architecture==$a)'
work=$(mktemp -d)
inputs=$work/inputs
mkdir "$inputs"
cp evidence/{Dockerfile,render.py} "$inputs"
cat "evidence/$arch.lock"
while read -r hash url; do
  [[ $url == https://files.pythonhosted.org/*.whl ]] || continue
  name=${url##*/}
  curl -fsS --retry 2 "$url" -o "$inputs/$name"
  echo "$hash  $inputs/$name" | sha256sum -c -
  echo "/inputs/$name --hash=sha256:$hash" >>"$inputs/requirements.txt"
done <"evidence/$arch.lock"
test "$(wc -l <"$inputs/requirements.txt")" = 2
lib=$(awk '$2=="pypdfium2_raw/libpdfium.so"{print $1}' "evidence/$arch.lock")
tag="local-182-$$"
prior="$tag-prior"
run=(docker run -i --rm --read-only --network=none --cap-drop=ALL
  --security-opt=no-new-privileges --memory=1g --memory-swap=1g --cpus=2
  --pids-limit=64 --tmpfs "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777")

# Build only the offline layer on the locally tagged real converter.
build_layer() {
  docker build --no-cache --network=none --progress=plain \
    --build-arg PRIOR="$prior" -t "$tag" "$inputs"
}

# Require pip's specific rejection for each missing or modified wheel.
negative_cases() {
  local wheel
  for wheel in "$inputs"/*.whl; do
    mv "$wheel" "$work/saved"
    if build_layer >"$work/out" 2>&1; then exit 1; fi
    grep -F 'No such file or directory' "$work/out"
    cp "$work/saved" "$wheel"
    printf x >>"$wheel"
    if build_layer >"$work/out" 2>&1; then exit 1; fi
    grep -F 'DO NOT MATCH THE HASHES' "$work/out"
    mv "$work/saved" "$wheel"
    echo "Rejected missing and altered ${wheel##*/}"
  done
}

# Record image IDs, platform, on-disk size and build output digests.
identity() {
  docker image inspect "$1" --format '{{.Id}} {{.Architecture}} {{.Size}}'
  test "$(docker image inspect "$1" --format '{{.Architecture}}')" = "$arch"
}

for pass in 1 2; do
  echo "Rebuild $pass"
  docker build --no-cache --progress=plain -t "$prior" -f docker/converter.Dockerfile .
  identity "$prior"
  if [[ $pass == 1 ]]; then negative_cases; fi
  build_layer
  identity "$tag"
  "${run[@]}" "$tag" sh -ec '
    test "$(id -u)" = 10001
    cd /sys/fs/cgroup
    grep -Fx 1073741824 memory.max
    grep -Fx "200000 100000" cpu.max
    grep -Fx 64 pids.max
    grep -E " /tmp tmpfs .*noexec" /proc/mounts
  '
  "${run[@]}" "$tag" sh -s -- "$lib" <evidence/inventory.sh >"$work/list"
  cat "$work/list"
  if grep 'not found' "$work/list" | grep '=>'; then exit 1; fi
  "${run[@]}" "$tag" sh -c "$(cat evidence/fixture.sh)" <evidence/two.fodt >"$work/two.pdf"
  for sample in {1..7}; do
    args=()
    if [[ $sample == 1 ]]; then args=(inventory); fi
    timeout 20 "${run[@]}" "$tag" python -I /render.py "${args[@]}" \
      <"$work/two.pdf" | tee -a "$work/renders"
  done
  docker tag "$prior" "$tag"
  test "$(docker image inspect "$prior" -f '{{.Id}}')" = "$(docker image inspect "$tag" -f '{{.Id}}')"
  "${run[@]}" "$tag" python -I -c 'import importlib.util as u
assert all(u.find_spec(name) is None for name in ("PIL", "pypdfium2", "pypdfium2_raw"))'
  "${run[@]}" "$tag" sh -c "$(cat evidence/fixture.sh)" <evidence/two.fodt >"$work/back.pdf"
  head -c 5 "$work/back.pdf" | grep -aFx '%PDF-'
  echo "Original image restored and Writer exported PDF"
done
test "$(grep -c '^pixels ' "$work/renders")" = 14
test "$(grep '^pixels ' "$work/renders" | sort -u | wc -l)" = 1
