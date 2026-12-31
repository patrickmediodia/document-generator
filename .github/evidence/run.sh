#!/usr/bin/env bash
# Build and exercise two committed app and converter pairs.
set -euo pipefail
umask 022
base=2e96d2ec44b56ef0b5687bdae9ee1697090dac74
candidate=605167172a09431629ef62e71d8462d1d71b4788
git merge-base --is-ancestor "$base" "$candidate"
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
