#!/bin/sh
# Lists the reference screenshots that differ from the commit, and tells the CI
# step that runs it whether there are any.
set -eu

unset CDPATH
cd "$(dirname "$0")/../.."
changes="$(git status --porcelain -- tests/e2e/screenshots)"
if [ -n "${changes}" ]; then
  printf '%s\n' "${changes}"
  if [ -n "${GITHUB_OUTPUT:-}" ]; then
    echo 'changed=true' >>"${GITHUB_OUTPUT}"
  fi
fi
