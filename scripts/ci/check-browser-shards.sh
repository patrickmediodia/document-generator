#!/bin/bash
# Verifies complete browser discovery and assigns the screenshot refresh.
set -euo pipefail

unset CDPATH
cd "$(dirname "$0")/../../tests/e2e"
lists=$(mktemp -d)
trap 'rm -rf "$lists"' EXIT

list_tests() {
  ./node_modules/.bin/playwright test --list "$@" | grep '^  \['
}

export LC_ALL=C
list_tests | sort >"$lists/all"
list_tests --shard=1/2 >"$lists/1"
list_tests --shard=2/2 >"$lists/2"
sort "$lists/1" "$lists/2" | diff -u "$lists/all" -

owner=$(grep -Fl ' › app/screenshots.spec.ts:' "$lists/1" "$lists/2" || true)
case "$owner" in
  "$lists/1" | "$lists/2")
    if [[ "$owner" == "$lists/$SHARD" ]]; then
      echo 'screenshots=true' >>"$GITHUB_OUTPUT"
    fi
    ;;
  *)
    echo "Keep the screenshot tests together in one browser shard." >&2
    exit 1
    ;;
esac
