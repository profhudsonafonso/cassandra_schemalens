#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 4 entrypoint. Every command verifies its prerequisite gates (benchmark cannot bypass
# preflight or correctness). Long Cassandra runs are detached (setsid nohup) and logged under scales_benchmarks_data/.
#   ./run_step04.sh recovery|preflight|correctness|freeze|benchmark|analyze|status [--benchmark iot|tpcx|tsbs]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; cd "$ROOT"
PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
CMD="${1:-}"; shift || true; BENCH=all
while [[ $# -gt 0 ]]; do case "$1" in --benchmark) BENCH="$2"; shift 2;; *) echo "unknown arg $1"; exit 2;; esac; done
gate() { "$PY" -c "import sys; sys.path.insert(0,'$HERE'); import common_s4 as C; C.require(*sys.argv[1].split(','), bench=sys.argv[2] if sys.argv[2]!='all' else None)" "$1" "$2"; }
sel() { [[ "$BENCH" == all || "$BENCH" == "$1" ]]; }
case "$CMD" in
  recovery)
    "$PY" "$HERE/preflight/preflight.py" disk
    [[ -f "$HERE/recovery/TSBS_MASTER_MANIFEST.json" ]] || "$PY" "$HERE/recovery/tsbs_recovery.py" extract
    "$PY" "$HERE/recovery/tsbs_recovery.py" validate; "$PY" "$HERE/recovery/tsbs_recovery.py" compat ;;
  preflight)
    gate recovery all
    "$PY" "$HERE/preflight/preflight.py" disk; "$PY" "$HERE/preflight/preflight.py" capacity ;;
  correctness)
    gate recovery,preflight all
    sel iot && "$PY" "$HERE/correctness/correctness.py" iot
    sel tpcx && "$PY" "$HERE/correctness/correctness.py" tpcx
    sel tsbs && "$PY" "$HERE/correctness/correctness.py" tsbs
    "$PY" "$HERE/correctness/correctness.py" gate ;;
  freeze)
    gate recovery,preflight all; "$PY" "$HERE/manifests/freeze_protocol.py" ;;
  benchmark)
    gate recovery,preflight all
    "$PY" "$HERE/preflight/preflight.py" disk
    [[ -f "$HERE/manifests/PROTOCOL_FREEZE.json" ]] || { echo "protocol not frozen: ./run_step04.sh freeze"; exit 2; }
    "$PY" -c "import sys; sys.path.insert(0,'$HERE/manifests'); import freeze_protocol as F, json; f=json.load(open('$HERE/manifests/PROTOCOL_FREEZE.json'))['harness_sha256']; assert f==F.harness_hashes(), 'harness changed after protocol freeze'"
    LOG="$ROOT/scales_benchmarks_data/step04_benchmark_${BENCH}.log"; CHAIN=""
    if sel iot;  then gate correctness iot;  CHAIN+="'$PY' '$HERE/benchmark/run_iot.py' benchmark --out '$HERE/benchmark/iot/run1' && "; fi
    if sel tpcx; then gate correctness tpcx; CHAIN+="'$PY' '$HERE/benchmark/run_tpcx.py' --out '$HERE/benchmark/tpcx/run1' && "; fi
    if sel tsbs; then gate correctness tsbs; CHAIN+="'$PY' '$HERE/benchmark/run_tsbs.py' --population nested --out '$HERE/benchmark/tsbs/nested_run1' && '$PY' '$HERE/benchmark/run_tsbs.py' --population historical --out '$HERE/benchmark/tsbs/historical_run1' && "; fi
    setsid nohup bash -c "${CHAIN} echo BENCHMARK_CHAIN_DONE; echo EXIT \$?" > "$LOG" 2>&1 < /dev/null &
    echo "detached -> $LOG" ;;
  analyze)
    "$PY" "$HERE/analysis/analyze.py" ;;
  status)
    for f in "$HERE"/benchmark/*/*/status.json; do [[ -f "$f" ]] && { echo "$f"; cat "$f"; echo; }; done
    tail -3 "$ROOT"/scales_benchmarks_data/step04_benchmark_*.log 2>/dev/null || true ;;
  *) echo "usage: $0 recovery|preflight|correctness|freeze|benchmark|analyze|status [--benchmark iot|tpcx|tsbs]"; exit 2 ;;
esac
