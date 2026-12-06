#!/bin/bash
# TaskForge verifier entrypoint (Harbor uploads tests/ to /tests).
# Reward: any pass_to_pass failure -> 0.0; else fraction of fail_to_pass passing.
# Exits non-zero WITHOUT a reward file only on an environment crash (null reward).
set -uo pipefail
mkdir -p /logs/verifier
cd /app/repo || exit 2
python3 /tests/run_tests.py \
  --repo /app/repo \
  --f2p /tests/fail_to_pass.json \
  --p2p /tests/pass_to_pass.json \
  --feature-dir /tests/feature \
  --regression-dir /tests/regression \
  --plugin-dir /tests/plugin \
  --out /logs/verifier \
  --package click
