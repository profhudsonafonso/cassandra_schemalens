#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 8 entrypoint: OFFLINE final analysis (no Cassandra, no performance campaign).
#   ./run_step08.sh coverage | partition | pareto | preservation | reduced | tpcx-proposal | explain | publication | test | status | all
# Every command only reads Steps 3-7 evidence and writes under step08_final_analysis/.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; cd "$HERE"
PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
guard() { if docker ps --format '{{.Names}}' | grep -q sl_scales_tsdb_rf3; then echo "NOTE: RF3 nodes are running; Step 8 never uses them"; fi
          pgrep -f "run7.py --benchmark" >/dev/null && { echo "GATE: a Step 7 benchmark is running; heavy offline scans are not started concurrently"; exit 3; } || true; }
split() { "$PY" - <<'EOF'
import csv, pathlib
src = pathlib.Path('partition_analysis'); dst = src / 'by_benchmark'
for f in sorted(src.glob('*.csv')):
    rows = list(csv.DictReader(f.open()))
    if not rows or 'benchmark' not in rows[0]:
        continue
    for b in ('iot', 'tpcx', 'tsbs'):
        (dst / b).mkdir(parents=True, exist_ok=True)
        with (dst / b / f.name).open('w', newline='') as o:
            w = csv.DictWriter(o, fieldnames=list(rows[0])); w.writeheader(); w.writerows(r for r in rows if r['benchmark'] == b)
print('per-benchmark tables written to partition_analysis/by_benchmark/')
EOF
}
case "${1:-}" in
  coverage) "$PY" scalability_analysis/coverage8.py ;;
  partition) guard; taskset -c 0-21 "$PY" partition_analysis/partition8.py run --jobs 16; "$PY" partition_analysis/partition8.py tables; split ;;
  pareto) "$PY" pareto_analysis/pareto8.py ;;
  preservation) "$PY" statistical_analysis/preservation8.py ;;
  reduced) guard; "$PY" supplementary_protocols/tsbs_reduced8.py; "$PY" supplementary_protocols/tsbs_runtime8.py ;;
  tpcx-proposal) cat supplementary_protocols/TPCX_COMPACTION_AWARE_PROTOCOL_V2.md ;;
  explain) "$PY" scalability_analysis/explain8.py ;;
  publication) (cd publication && "$PY" build_pub8.py && for l in EN PT; do pdflatex -interaction=nonstopmode -halt-on-error schemalens_tsdb_final_results_${l}_standalone.tex >/dev/null && pdflatex -interaction=nonstopmode -halt-on-error schemalens_tsdb_final_results_${l}_standalone.tex >/dev/null && echo "$l compiled"; done) ;;
  test) "$PY" -m pytest tests -q -p no:cacheprovider ;;
  status) "$PY" -c "import csv; [print(r['benchmark'], r['scale'], r['performance_status'], r['timed_records_recounted']) for r in csv.DictReader(open('scalability_analysis/COVERAGE_MATRIX.csv'))]" ;;
  all) "$0" coverage; "$0" partition; "$0" pareto; "$0" preservation; "$0" reduced; "$0" explain; "$0" publication; "$0" test ;;
  *) echo "usage: $0 coverage|partition|pareto|preservation|reduced|tpcx-proposal|explain|publication|test|status|all"; exit 2 ;;
esac
