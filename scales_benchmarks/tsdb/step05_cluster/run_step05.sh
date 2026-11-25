#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 5 entrypoint (3-node RF3, S0). Every command verifies its prerequisite gates.
#   ./run_step05.sh preflight|cluster-up|cluster-verify|correctness|freeze|benchmark|analyze|status|cleanup [--benchmark iot|tpcx|tsbs] [--confirm]
# Runs are resumable: a completed output directory is never overwritten (run5.py refuses existing paths).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; cd "$HERE"
PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
CMD="${1:-}"; shift || true; BENCH=all; CONFIRM=""
while [[ $# -gt 0 ]]; do case "$1" in --benchmark) BENCH="$2"; shift 2;; --confirm) CONFIRM=--confirm; shift;; *) echo "unknown $1"; exit 2;; esac; done
jget() { "$PY" -c "import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))" "$1" "$2"; }
need() { [[ -f "$1" ]] || { echo "GATE: missing $1"; exit 3; }; [[ "$(jget "$1" "$2")" == "True" ]] || { echo "GATE FAILED: $1 ($2)"; exit 3; }; }
step4_gates() { need "$ROOT/scales_benchmarks/tsdb/step04_single_node/correctness/CORRECTNESS_GATE.json" "all(d[b]['gate']=='PASS' for b in ('iot','tpcx','tsbs'))"
                need "$ROOT/scales_benchmarks/tsdb/step04_single_node/manifests/PROTECTED_HASHES_AFTER.json" "d['comparison']['identical']"; }
sel() { [[ "$BENCH" == all || "$BENCH" == "$1" ]]; }
case "$CMD" in
  preflight) step4_gates; "$PY" preflight/preflight5.py hardware; "$PY" preflight/preflight5.py disk ;;
  cluster-up)
    need preflight/HARDWARE_PREFLIGHT.json "d['readiness']=='READY'"; need preflight/DISK_PREFLIGHT.json "d['status']=='PASS'"
    "$PY" cluster/cluster_ctl.py up ;;
  cluster-verify)
    "$PY" cluster/cluster_ctl.py verify
    [[ -f cluster/REPLICATION_VALIDATION.json ]] || "$PY" cluster/cluster_ctl.py replication
    need cluster/CLUSTER_VALIDATION.json "d['status']=='PASS'"; need cluster/REPLICATION_VALIDATION.json "d['status']=='PASS'" ;;
  correctness)
    need cluster/REPLICATION_VALIDATION.json "d['status']=='PASS'"
    sel iot  && { [[ -d correctness/iot_run ]]   || "$PY" run5.py --benchmark iot  --mode correctness --out correctness/iot_run; }
    sel tpcx && { [[ -d correctness/tpcx_smoke ]] || "$PY" run5.py --benchmark tpcx --mode correctness --out correctness/tpcx_smoke; }
    sel tsbs && { [[ -d correctness/tsbs_live ]]  || "$PY" run5.py --benchmark tsbs --mode correctness --out correctness/tsbs_live; }
    "$PY" correctness/correctness5.py ;;
  freeze) need correctness/CORRECTNESS_GATE.json "all(d[b]['gate']=='PASS' for b in ('iot','tpcx','tsbs'))"; "$PY" manifests/freeze5.py ;;
  benchmark)
    need manifests/PROTOCOL_FREEZE.json "d['status'].startswith('FROZEN')"
    "$PY" -c "import sys; sys.path.insert(0,'manifests'); import freeze5 as F, json; assert json.load(open('manifests/PROTOCOL_FREEZE.json'))['code_sha256']==F.code_hashes(), 'adapter/harness changed after freeze'"
    "$PY" preflight/preflight5.py disk; need preflight/DISK_PREFLIGHT.json "d['status']=='PASS'"
    "$PY" cluster/cluster_ctl.py verify; LOG="$ROOT/scales_benchmarks_data/step05_benchmark_${BENCH}.log"; CHAIN=""
    for b in iot tpcx tsbs; do
      sel $b || continue
      need correctness/CORRECTNESS_GATE.json "d['$b']['gate']=='PASS'"
      out="benchmark/$b/run1"; [[ $b == tsbs ]] && out="benchmark/tsbs/nested_run1"
      [[ -d "$out" ]] && { echo "$b already completed/started at $out (not overwritten)"; continue; }
      CHAIN+="'$PY' run5.py --benchmark $b --mode benchmark --out '$out' && "
    done
    setsid nohup bash -c "${CHAIN} echo BENCHMARK_CHAIN_DONE; echo EXIT \$?" > "$LOG" 2>&1 < /dev/null &
    echo "detached (one benchmark at a time) -> $LOG" ;;
  analyze) "$PY" analysis/analyze5.py ;;
  status) for f in benchmark/*/*/status.json correctness/*/status.json; do [[ -f "$f" ]] && { echo "$f"; cat "$f"; echo; }; done
          docker ps --format '{{.Names}} {{.Status}}' | grep sl_scales_tsdb_rf3 || true ;;
  cleanup) "$PY" cluster/cluster_ctl.py cleanup $CONFIRM ;;
  *) echo "usage: $0 preflight|cluster-up|cluster-verify|correctness|freeze|benchmark|analyze|status|cleanup [--benchmark b]"; exit 2 ;;
esac
