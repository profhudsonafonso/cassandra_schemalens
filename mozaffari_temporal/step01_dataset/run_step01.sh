#!/usr/bin/env bash
# Step 01: Employees dataset (test_db) and scales. Offline; no Cassandra.
#   ./run_step01.sh all | validate | canonical | derived | preflight | test | manifest
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"; PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
cd "$HERE"
case "${1:-}" in
  all|validate|canonical|derived|preflight) "$PY" run01.py "$1" ;;
  test) cd "$ROOT" && "$PY" -m pytest mozaffari_temporal/step01_dataset/tests -q -p no:cacheprovider ;;
  manifest) "$PY" - <<'PYEOF'
import hashlib, json, pathlib
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
here = pathlib.Path('.').resolve(); repo = here.parents[1]
ins = {str(p.relative_to(repo)): h(p) for p in sorted((repo / 'mozaffari_temporal/source/test_db').glob('*.dump'))}
outs = {p.name: h(p) for p in sorted(here.glob('*')) if p.is_file() and p.suffix in ('.json', '.csv', '.py', '.sh', '.md')}
data = {str(p.relative_to(repo)): h(p) for p in sorted((repo / 'scales_benchmarks_data/mozaffari_employees/SF1').glob('*.gz'))}
pathlib.Path('manifests').mkdir(exist_ok=True)
(here / 'manifests/STEP01_IO_SHA256.json').write_text(json.dumps({'inputs': ins, 'outputs': outs, 'data_outside_git': data}, indent=1, sort_keys=True) + '\n')
print('manifest', len(ins), len(outs), len(data))
PYEOF
  ;;
  *) echo "usage: $0 all|validate|canonical|derived|preflight|test|manifest"; exit 2 ;;
esac
