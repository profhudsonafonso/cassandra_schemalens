#!/usr/bin/env bash
# Step 02: formal workload, mixes, deterministic sequences, instance pools and stateful oracle. Offline.
#   ./run_step02.sh workload | expected | test | manifest
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"; PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
cd "$HERE"
case "${1:-}" in
  workload) "$PY" workload02.py ;;
  expected) "$PY" expected02.py ;;
  test) cd "$ROOT" && "$PY" -m pytest mozaffari_temporal/step02_workload_oracle/tests -q -p no:cacheprovider ;;
  manifest) "$PY" -c "
import hashlib, json, pathlib
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); d = pathlib.Path('.')
pathlib.Path('manifests').mkdir(exist_ok=True)
outs = {str(p): h(p) for p in sorted(d.rglob('*')) if p.is_file() and 'manifests' not in p.parts and '__pycache__' not in p.parts}
json.dump({'outputs': outs, 'inputs': {'GATE00_DECISIONS.json': h(pathlib.Path('../step00_contract/GATE00_DECISIONS.json')),
           'STAGE2_STATISTICS.json': h(pathlib.Path('../step01_dataset/STAGE2_STATISTICS.json'))}}, open('manifests/STEP02_IO_SHA256.json', 'w'), indent=1, sort_keys=True)
print('manifest', len(outs))" ;;
  *) echo "usage: $0 workload|expected|test|manifest"; exit 2 ;;
esac
