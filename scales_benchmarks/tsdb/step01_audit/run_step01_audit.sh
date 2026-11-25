#!/usr/bin/env bash
# SCALES_BENCHMARKS - Step 1 of 8: TSDB benchmark consistency and completeness audit (descriptive, offline).
#   INPUTS (repository files + evidence/)  ->  AUDIT PROCESSING (run_step01_audit.py)  ->  01..10 CSV/JSON  ->  TESTS
# Never starts Cassandra and never calls a benchmark runner.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
PY="${PY:-$ROOT/.venv/bin/python}"
[[ -x "$PY" ]] || { echo "run ./reproduce.sh setup first"; exit 2; }
cd "$ROOT"
"$PY" "$HERE/run_step01_audit.py" --out "$HERE"
"$PY" -m pytest "$HERE/tests" -q
