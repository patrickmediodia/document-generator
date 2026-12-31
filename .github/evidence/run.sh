#!/usr/bin/env bash
# Build and exercise two committed app and converter pairs.
set -euo pipefail
umask 022
base=5343ff6a422cbd2b62a46defd1d439463cc826ca
candidate=1ab6cc74142f45fd8950d53f181e7a6af87cdb09
git merge-base --is-ancestor 4e9671d "$candidate"
for rev in "$base" "$candidate"; do
  git cat-file -e "$rev^{commit}"
  tree="$RUNNER_TEMP/$rev"
  mkdir "$tree"
  git archive "$rev" | tar -x -C "$tree"
  for service in app converter; do
    docker build --no-cache -t "gallery-$service-${rev:0:7}" \
      -f "$tree/docker/$service.Dockerfile" "$tree"
  done
done
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends poppler-utils
export PYTHONPATH="$RUNNER_TEMP/$candidate/backend/api/tests/helpers/word"
python3 -u .github/evidence/measure.py
