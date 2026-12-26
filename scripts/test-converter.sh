#!/bin/sh
# Builds the converter's images and runs its tests. It needs a container
# runtime: Docker, or the one that CONVERTER_RUNTIME names.
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
runtime="${CONVERTER_RUNTIME:-docker}"
if ! "$runtime" info >/dev/null 2>&1; then
  echo "test-converter.sh: cannot run containers with '$runtime'" >&2
  exit 1
fi

started=$(date +%s)
"$runtime" build --file docker/converter.Dockerfile --target test \
  --tag docgen-converter-test .
"$runtime" build --file docker/converter.Dockerfile \
  --tag docgen-converter-real .
echo "Built the images in $(($(date +%s) - started)) seconds."

# Only programs inside the image are started here, none of the service's.
"$runtime" run --rm --network=none docgen-converter-real \
  dpkg-query --show 'libreoffice-writer-nogui' 'libreoffice-math-nogui' 'fonts-*'
"$runtime" image inspect --format='Image size: {{.Size}} bytes' \
  docgen-converter-real

started=$(date +%s)
cd backend
CONVERTER_RUNTIME="$runtime" uv run --locked python -m pytest -rs \
  --durations=10 converter/tests
echo "Ran the tests in $(($(date +%s) - started)) seconds."
