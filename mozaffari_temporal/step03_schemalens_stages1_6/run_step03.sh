#!/usr/bin/env bash
# Step 03: SchemaLens Stages 1-6 (unmodified V9 implementation via sl9_adapter) on the Employees TUML. Offline; no latency.
#   ./run_step03.sh run | test | manifest
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"; PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
cd "$HERE"
case "${1:-}" in
  run) "$PY" run03.py ;;
  test) cd "$ROOT" && "$PY" -m pytest mozaffari_temporal/step03_schemalens_stages1_6/tests -q -p no:cacheprovider ;;
  manifest) "$PY" -c "
import hashlib, json, pathlib
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); d = pathlib.Path('.')
pathlib.Path('manifests').mkdir(exist_ok=True)
outs = {str(p): h(p) for p in sorted(d.rglob('*')) if p.is_file() and 'manifests' not in p.parts and '__pycache__' not in p.parts}
ins = {k: h(pathlib.Path(v)) for k, v in {'STAGE2_STATISTICS.json': '../step01_dataset/STAGE2_STATISTICS.json', 'MIXES.json': '../step02_workload_oracle/MIXES.json',
       'catalog.yaml': '../../rubis/v9_original/schemalens_v9/catalog.yaml'}.items()}
json.dump({'inputs': ins, 'outputs': outs}, open('manifests/STEP03_IO_SHA256.json', 'w'), indent=1, sort_keys=True)
print('manifest', len(outs))" ;;
  *) echo "usage: $0 run|test|manifest"; exit 2 ;;
esac
