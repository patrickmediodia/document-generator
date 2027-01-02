#!/bin/bash
# Runs the installed Playwright tests natively or in CI's browser image.
set -euo pipefail

if [[ ${PLAYWRIGHT_IN_DOCKER:-} != 1 ]]; then
  exec ./node_modules/.bin/playwright "$@"
fi

unset CDPATH
cd "$(dirname "$0")/../../tests/e2e"
image=mcr.microsoft.com/playwright:v1.66.1-noble@sha256:6e51ecafc37cbc4a35e851b5610767561f89e7f0de7d2e91032b74a24f854199
version=$(node -p 'require("@playwright/test/package.json").version')
if [[ "$image" != *":v$version-noble@"* ]]; then
  echo "Update the Playwright tag to v$version-noble and its digest in scripts/ci/playwright.sh." >&2
  exit 1
fi

root=$(cd ../.. && pwd)
if [[ $1 == pull ]]; then
  exec "$root/scripts/ci/download.sh" "Playwright image" docker pull "$image"
fi
shift

node_root=$(dirname "$(dirname "$(readlink -f "$(command -v node)")")")
uv=$(readlink -f "$(command -v uv)")
python=$("$root/backend/.venv/bin/python" -c 'import pathlib, sys
print(pathlib.Path(sys._base_executable).parent.parent)')
mkdir -p test-results
options=()
if [[ ${DOCGEN_TEST_SIGN_IN:-} == 1 ]]; then
  trial=$(dirname "$DOCGEN_ACCOUNT_KEY_FILE")
  options+=(-v "$trial:$trial:ro" -v "$DOCGEN_FRONTEND_DIR:$DOCGEN_FRONTEND_DIR:ro"
    -v "$root/frontend/src/app-name.json:$root/frontend/src/app-name.json:ro"
    -e DOCGEN_TEST_SIGN_IN -e DOCGEN_ACCOUNT_KEY_FILE -e DOCGEN_SIGN_IN_SECRET_FILE
    -e DOCGEN_DATA_DIR=/tmp/library -e DOCGEN_FRONTEND_DIR -e DOCGEN_PUBLIC_ADDRESS
    -e DOCGEN_SIGN_IN_ISSUER -e DOCGEN_SIGN_IN_CLIENT_ID -e DOCGEN_SIGN_IN_GROUP
    -e DOCGEN_SIGN_IN_ADMIN_GROUP -e DOCGEN_SIGN_IN_SCOPES)
else
  mkdir -p "$root"/frontend/{node_modules/.vite,node_modules/.vite-temp,.tanstack}
  options+=(-v "$root/frontend:$root/frontend:ro" -e BROWSER_SEED
    --tmpfs "$root/frontend/node_modules/.vite:mode=1777"
    --tmpfs "$root/frontend/node_modules/.vite-temp:mode=1777"
    --tmpfs "$root/frontend/.tanstack:mode=1777"
    -v "$PWD/screenshots:$PWD/screenshots")
fi
exec docker run --rm --init --pull never --network host --shm-size=1g \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -e CI \
  -v "$PWD:$PWD:ro" -w "$PWD" -v "$PWD/test-results:$PWD/test-results" \
  -v "$root/backend:$root/backend:ro" -v "$python:$python:ro" \
  -v "$node_root:$node_root:ro" -v "$uv:/tools/uv:ro" -e UV_OFFLINE=1 \
  -e PATH="$node_root/bin:/tools:$python/bin:/usr/local/bin:/usr/bin:/bin" \
  "${options[@]}" "$image" ./node_modules/.bin/playwright test --output=test-results/run "$@"
