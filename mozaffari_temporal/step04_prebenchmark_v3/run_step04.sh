#!/usr/bin/env bash
# Step 04: Stage 7/8 V3 (unmodified) on the Employees space; freeze/verify; diagnostics for GATE 04. Offline.
#   ./run_step04.sh verify | diagnostics | test
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"; PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
cd "$HERE"
case "${1:-}" in
  verify) "$PY" run04.py verify ;;
  diagnostics) "$PY" diag04.py ;;
  test) cd "$ROOT" && "$PY" -m pytest mozaffari_temporal/step04_prebenchmark_v3/tests -q -p no:cacheprovider ;;
  *) echo "usage: $0 verify|diagnostics|test"; exit 2 ;;
esac
