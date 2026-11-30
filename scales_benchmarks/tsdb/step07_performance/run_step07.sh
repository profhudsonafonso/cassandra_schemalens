#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 7 entrypoint: cross-scale RF3 performance (frozen protocol, swap-remediated cluster).
#   ./run_step07.sh preflight | cleanup-plan | swap-plan | freeze | correctness | benchmark | analyze | status
#   selectors: --benchmark iot|tpcx|tsbs  --scale S0|S1|S2|S3
# Cleanup and swap changes are NOT performed by this script without their own recorded authorization
# (manifests/USER_DECISIONS.json + plan hashes; cleanup7.py execute; swap: docker update recorded in preflight/SWAP_VERIFICATION.json).
# Resumable: a COMPLETE run is skipped; a failed run is kept and retried as attempt N+1 in fresh keyspaces.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; cd "$HERE"
PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
CMD="${1:-}"; shift || true; BENCH=""; SCALE=""
while [[ $# -gt 0 ]]; do case "$1" in --benchmark) BENCH="$2"; shift 2;; --scale) SCALE="$2"; shift 2;; *) echo "unknown $1"; exit 2;; esac; done
jget() { "$PY" -c "import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))" "$1" "$2"; }
need() { [[ -f "$1" ]] || { echo "GATE: missing $1"; exit 3; }; [[ "$(jget "$1" "$2")" == "True" ]] || { echo "GATE FAILED: $1 ($2)"; exit 3; }; }
dir_of() { local b=$1 s=$2 m=$3; if [[ $m == correctness ]]; then echo "correctness/${b}_${s}"; elif [[ $b == tsbs ]]; then echo "benchmark/tsbs/${s}-N"; else echo "benchmark/${b}/${s}"; fi; }
last_status() { local d=$1; local f; f=$(ls -1 "$d"/run*_RUN7.json 2>/dev/null | sort -V | tail -1 || true); [[ -n "$f" ]] && jget "$f" "d['status']" || echo PENDING; }
in_scope() { "$PY" -c "import json,sys; d=json.load(open('manifests/PROTOCOL_FREEZE.json')); sys.exit(0 if sys.argv[2] in d['scope']['measured'][sys.argv[1]] else 1)" "$1" "$2"; }
common_gates() {
  need preflight/SWAP_VERIFICATION.json "d['status']=='SWAP_REMEDIATION_VERIFIED'"
  need manifests/CLEANUP_LOG.json "d['dropped']>0"
  need manifests/CLEANUP_VERIFICATION_POST.json "d['status']=='VERIFIED_NO_FILES'"
  need manifests/PROTOCOL_FREEZE.json "d['status'].startswith('FROZEN')"
  "$PY" -c "import sys,json; sys.path.insert(0,'manifests'); import freeze7 as F; assert json.load(open('manifests/PROTOCOL_FREEZE.json'))['code_sha256']==F.code_hashes(), 'code changed after the Step 7 freeze'"
  [[ -f manifests/ABORT.flag ]] && { echo "GATE: abort flag present: $(cat manifests/ABORT.flag)"; exit 3; } || true
}
run_one() {   # benchmark scale mode
  local b=$1 s=$2 m=$3 d st n
  d=$(dir_of "$b" "$s" "$m"); mkdir -p "$d"; st=$(last_status "$d")
  [[ "$st" == COMPLETE ]] && { echo "$b $s $m already COMPLETE (not re-run)"; return 0; }
  n=$(( $( (ls -1 "$d"/run*_RUN7.json 2>/dev/null || true) | wc -l) + 1 ))
  taskset -c 8-11 "$PY" run7.py --benchmark "$b" --scale "$s" --mode "$m" --out "$d/run$n" --attempt "$n"
}
case "$CMD" in
  preflight) "$PY" preflight/estimate_tsbs.py >/dev/null; "$PY" preflight/preflight7.py all ;;
  cleanup-plan) "$PY" -c "import json; d=json.load(open('preflight/CLEANUP_VERIFICATION.json')); print(json.dumps({k: d[k] for k in ('status','plan_keyspaces','plan_allocated_bytes_now','step6_smoke_keyspaces_not_in_plan','proposed_command','authorization')}, indent=1))"
                [[ -f manifests/CLEANUP_LOG.json ]] && jget manifests/CLEANUP_LOG.json "{k: d[k] for k in ('dropped','measured_reclaimed_bytes','remaining_bytes_in_dropped_dirs')}" || true ;;
  swap-plan) jget preflight/SWAP_PLAN.json "d['proposed']"; [[ -f preflight/SWAP_VERIFICATION.json ]] && jget preflight/SWAP_VERIFICATION.json "d['status']" || true ;;
  freeze) need preflight/SWAP_VERIFICATION.json "d['status']=='SWAP_REMEDIATION_VERIFIED'"; "$PY" manifests/freeze7.py ;;
  correctness|benchmark)
    common_gates
    [[ -n "$BENCH" && -n "$SCALE" ]] || { echo "use --benchmark and --scale"; exit 2; }
    in_scope "$BENCH" "$SCALE" || { echo "$BENCH $SCALE is BLOCKED by the frozen scope: $(jget manifests/PROTOCOL_FREEZE.json "d['scope']['blocked'].get('$BENCH',{}).get('$SCALE')")"; exit 3; }
    if [[ "$CMD" == benchmark ]]; then
      [[ "$(last_status "$(dir_of "$BENCH" "$SCALE" correctness)")" == COMPLETE ]] || { echo "GATE: correctness $BENCH $SCALE not COMPLETE"; exit 3; }
      prev=$(echo "S0 S1 S2 S3" | tr ' ' '\n' | grep -B1 -x "$SCALE" | head -1)
      if [[ "$SCALE" != S0 ]]; then [[ "$(last_status "$(dir_of "$BENCH" "$prev" benchmark)")" == COMPLETE ]] || { echo "GATE: $BENCH $prev benchmark not COMPLETE"; exit 3; }; fi
    fi
    run_one "$BENCH" "$SCALE" "$CMD" ;;
  analyze) "$PY" analysis/analyze7.py ;;
  status)  # read-only
    "$PY" - <<'EOF'
import json, glob, os
fz = json.load(open('manifests/PROTOCOL_FREEZE.json')) if os.path.exists('manifests/PROTOCOL_FREEZE.json') else None
for b in ('iot', 'tpcx', 'tsbs'):
    for s in ('S0', 'S1', 'S2', 'S3'):
        row = []
        for m in ('correctness', 'benchmark'):
            d = f'correctness/{b}_{s}' if m == 'correctness' else (f'benchmark/tsbs/{s}-N' if b == 'tsbs' else f'benchmark/{b}/{s}')
            runs = sorted(glob.glob(f'{d}/run*_RUN7.json'))
            st = json.load(open(runs[-1]))['status'] if runs else 'PENDING'
            if fz and s in fz['scope']['blocked'].get(b, {}):
                st = fz['scope']['blocked'][b][s].split(' ')[0]
            row.append(f'{m}={st} (attempts {len(runs)})')
        print(f'{b:5} {s}: ' + ' | '.join(row))
print('abort flag:', open('manifests/ABORT.flag').read() if os.path.exists('manifests/ABORT.flag') else 'none')
EOF
    ;;
  *) echo "usage: $0 preflight|cleanup-plan|swap-plan|freeze|correctness|benchmark|analyze|status [--benchmark b --scale S]"; exit 2 ;;
esac
