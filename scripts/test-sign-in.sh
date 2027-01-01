#!/bin/sh
# Runs the API with a temporary library and a real Dex provider on Linux.
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
trial=$(mktemp -d)
trap 'rm -rf "$trial"' EXIT
printf 'dex-trial-only' >"$trial/client"
head -c 32 /dev/urandom >"$trial/key"
export DOCGEN_ACCOUNT_KEY_FILE="$trial/key"
export DOCGEN_SIGN_IN_SECRET_FILE="$trial/client"
export DOCGEN_DATA_DIR="$trial/library"
(cd frontend && npm run build)
export DOCGEN_FRONTEND_DIR="$PWD/frontend/dist"
export DOCGEN_PUBLIC_ADDRESS=http://localhost:18557
export DOCGEN_SIGN_IN_ISSUER=http://127.0.0.1:18556
export DOCGEN_SIGN_IN_CLIENT_ID=studio
export DOCGEN_SIGN_IN_GROUP=members
export DOCGEN_SIGN_IN_ADMIN_GROUP=administrators
export DOCGEN_SIGN_IN_SCOPES='openid profile groups'

# The provider must reach the app's loopback address for logout.
dex=$(docker run --rm -d --user "$(id -u):$(id -g)" \
  -v "$PWD/tests/sign-in/dex.yaml:/trial.yaml:ro" --network host -e DEX_SESSIONS_ENABLED=true \
  --entrypoint dex ghcr.io/dexidp/dex:v2.46.1 serve /trial.yaml)
trap 'rm -rf "$trial"; docker stop "$dex" >/dev/null' EXIT
curl -fs --retry 10 --retry-connrefused --retry-delay 1 \
  "$DOCGEN_SIGN_IN_ISSUER/.well-known/openid-configuration" >/dev/null || {
  echo "Dex did not start. Check that loopback port 18556 is free." >&2
  exit 1
}
cd tests/e2e
DOCGEN_TEST_SIGN_IN=1 ../../scripts/ci/playwright.sh test "$@"
