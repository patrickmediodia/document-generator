#!/bin/sh
# Downloads the Lean that the proof names, checks it and unpacks it.
# Usage: install-lean.sh [FOLDER], on Linux with an x86-64 processor.
set -eu

# Of the Linux archive of the version in tests/proofs/lean-toolchain.
sha256=dd354d8f12414de3ca9c53290c70c38f4272bd6d6c9b659da24fd3438873bea1

unset CDPATH
folder="${1:-${RUNNER_TEMP:?name a folder for Lean}}"
mkdir -p "${folder}"
folder="$(cd "${folder}" && pwd)"
toolchain="$(cat "$(dirname "$0")/../../tests/proofs/lean-toolchain")"
version="${toolchain##*:v}"
name="lean-${version}-linux"
archive="${folder}/${name}.tar.zst"
releases='https://github.com/leanprover/lean4/releases/download'
curl -sSfL --retry 3 -o "${archive}" "${releases}/v${version}/${name}.tar.zst"
printf '%s  %s\n' "${sha256}" "${archive}" | sha256sum --check
tar --zstd -xf "${archive}" -C "${folder}"
# Later steps of a CI job find Lean here.
if [ -n "${GITHUB_PATH:-}" ]; then
  printf '%s\n' "${folder}/${name}/bin" >>"${GITHUB_PATH}"
else
  echo "Add this to PATH: ${folder}/${name}/bin"
fi
