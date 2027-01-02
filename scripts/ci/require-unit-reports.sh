#!/bin/bash
# Require every unit job to pass and supply a distinct coverage artifact ID.
set -eu

if [[ "$PAGE" != success || "$BACKEND1" != success || "$BACKEND2" != success ]]; then
  echo 'Every unit job must pass. Check the page job and both backend jobs.' >&2
  exit 1
fi

ids=("$PAGE_ID" "$BACKEND1_ID" "$BACKEND2_ID")
for id in "${ids[@]}"; do
  if [[ ! "$id" =~ ^[1-9][0-9]*$ ]]; then
    echo 'Check that each unit job uploaded its own coverage report.' >&2
    exit 1
  fi
done

if [[ "$PAGE_ID" == "$BACKEND1_ID" || "$PAGE_ID" == "$BACKEND2_ID" || "$BACKEND1_ID" == "$BACKEND2_ID" ]]; then
  echo 'Check that each unit job uploaded its own coverage report.' >&2
  exit 1
fi
