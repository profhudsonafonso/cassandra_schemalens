#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 2 (offline). Order matters: hashes BEFORE -> captures -> build -> tests -> hashes AFTER.
# No Cassandra. The TSBS query generator runs in a disposable golang:1.22.5 container (--rm); the IoT generator in a local JVM.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; PY="$ROOT/.venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1
cd "$ROOT"
"$PY" "$HERE/run_step02_contracts.py" before
"$HERE/iot_capture/capture.sh" 200
"$HERE/tsbs_fidelity/run_official.sh"
python3 "$HERE/tsbs_fidelity/parse_official.py"
"$PY" "$HERE/run_step02_contracts.py" build
"$PY" -m pytest "$HERE/tests" -q -p no:cacheprovider
"$PY" "$HERE/run_step02_contracts.py" after
