#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 6 entrypoint: empirical RF3 storage calibration (no latency benchmark).
#   ./run_step06.sh preflight | freeze | calibrate [--benchmark b --scale S] | validate | analyze | capacity | status
#   ./run_step06.sh cleanup-plan            # writes manifests/CLEANUP_PLAN.json (nothing is removed)
#   ./run_step06.sh cleanup --confirm PLAN_SHA256   # only with explicit user authorization; Step 6-owned keyspaces only
# Every command verifies its prerequisite gates; calibration is resumable (completed deployments are skipped, partial
# attempts are kept and retried in a new keyspace); a later scale never bypasses a failed lower scale.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; cd "$HERE"
PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
CMD="${1:-}"; shift || true; BENCH=""; SCALE=""; CONFIRM=""
while [[ $# -gt 0 ]]; do case "$1" in --benchmark) BENCH="$2"; shift 2;; --scale) SCALE="$2"; shift 2;; --confirm) CONFIRM="$2"; shift 2;; *) echo "unknown $1"; exit 2;; esac; done
jget() { "$PY" -c "import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))" "$1" "$2"; }
need() { [[ -f "$1" ]] || { echo "GATE: missing $1"; exit 3; }; [[ "$(jget "$1" "$2")" == "True" ]] || { echo "GATE FAILED: $1 ($2)"; exit 3; }; }
case "$CMD" in
  preflight)
    need "$ROOT/scales_benchmarks/tsdb/step05_cluster/cluster/CLUSTER_VALIDATION.json" "d['status']=='PASS'"
    need "$ROOT/scales_benchmarks/tsdb/step05_cluster/manifests/PROTECTED_HASHES_AFTER.json" "d['comparison']['identical']"
    "$PY" preflight/preflight6.py hardware; "$PY" preflight/preflight6.py disk preflight; "$PY" preflight/preflight6.py cluster
    "$PY" prep6.py integrity
    [[ -f manifests/TSBS_SHARDS.json ]] || "$PY" prep6.py shards
    [[ -f correctness/LOADER_EQUIVALENCE.json ]] || "$PY" prep6.py equivalence ;;
  freeze)
    for f in preflight/HARDWARE_PREFLIGHT.json preflight/CLUSTER_PREFLIGHT.json correctness/DATASET_INTEGRITY.json manifests/TSBS_SHARDS.json correctness/LOADER_EQUIVALENCE.json; do
      need "$f" "d.get('status', d.get('readiness'))in('PASS','READY')"; done
    "$PY" manifests/freeze6.py ;;
  calibrate)
    need manifests/CALIBRATION_FREEZE.json "d['status'].startswith('FROZEN')"
    [[ -f manifests/ABORT.flag ]] && { echo "GATE: abort flag present: $(cat manifests/ABORT.flag)"; exit 3; }
    "$PY" preflight/preflight6.py disk "before calibrate ${BENCH:-all} ${SCALE:-all}"
    if [[ -n "$BENCH" && -n "$SCALE" ]]; then
      taskset -c 16-21 "$PY" calibrate6.py --benchmark "$BENCH" --scale "$SCALE"
    else
      for s in S0 S1 S2 S3; do for b in iot tpcx tsbs; do taskset -c 16-21 "$PY" calibrate6.py --benchmark "$b" --scale "$s" || exit $?; done; done
    fi ;;
  validate) "$PY" -c "
import json,glob
for p in sorted(glob.glob('calibration/*/*/SCALE_STATUS.json')): print(p, json.load(open(p))['status'])
for p in sorted(glob.glob('calibration/*/*/*/RESULT.json')):
    r=json.load(open(p)); print(r['benchmark'], r['scale'], r['deployment'], r['status'], {k: v['status'] for k, v in r['validation'].items()})" ;;
  analyze) "$PY" analysis/analyze6.py ;;
  capacity) "$PY" analysis/capacity6.py ;;
  status) "$PY" preflight/preflight6.py disk status
          for p in calibration/*/*/SCALE_STATUS.json; do [[ -f "$p" ]] && echo "$p $(jget "$p" "d['status']")"; done
          [[ -f manifests/ABORT.flag ]] && echo "ABORT FLAG: $(cat manifests/ABORT.flag)" || true ;;
  cleanup-plan) "$PY" cleanup6.py plan ;;
  cleanup) [[ -n "$CONFIRM" ]] || { echo "cleanup needs --confirm <sha256 of manifests/CLEANUP_PLAN.json> after explicit authorization"; exit 3; }
           "$PY" cleanup6.py execute "$CONFIRM" ;;
  *) echo "usage: $0 preflight|freeze|calibrate|validate|analyze|capacity|status|cleanup-plan|cleanup"; exit 2 ;;
esac
