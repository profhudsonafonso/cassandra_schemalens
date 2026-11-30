#!/usr/bin/env bash
# Step 3 generation chain (smallest -> largest); each `gen` re-checks the disk rule and records SKIPPED_CAPACITY / FAILED_SCALE.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"; cd "$ROOT"
export PYTHONDONTWRITEBYTECODE=1
R=scales_benchmarks/tsdb/step03_datasets/run_step03_datasets.py; P=.venv/bin/python
for s in S0R; do $P $R gen iot $s; $P $R gen tsbs $s; done
$P $R gen tpcx S0
for s in S1 S2 S3; do $P $R gen iot $s; $P $R gen tpcx $s; $P $R gen tsbs $s; done
echo GENERATION_CHAIN_DONE
