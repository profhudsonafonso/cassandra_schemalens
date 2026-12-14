#!/usr/bin/env bash
# SCALES_BENCHMARKS Step 8D entrypoint: OFFLINE code-grounded scientific audit (no Cassandra, no performance execution).
#   ./run_step08d.sh audit        integrity gate (check vs BEFORE), historical hash verification, reconstruction-job fingerprints
#   ./run_step08d.sh uniqueness   EXPENSIVE replay (~9 CPU-h, 14 workers): S0-S2 all benchmarks + S3 IoT/TPCx; reuses finished jobs
#   ./run_step08d.sh uniq-tables  build the uniqueness CSVs from uniqueness/jobs (cheap)
#   ./run_step08d.sh derived      scalability, preservation, statistics (original bootstrap reproduction + sensitivity), pareto, partition, q8
#   ./run_step08d.sh publication  revised EN/PT LaTeX + standalone PDFs
#   ./run_step08d.sh test         Step 8D tests
#   ./run_step08d.sh all          check -> audit -> uniq-tables -> derived -> publication -> test -> after (exit 1 if protected inputs changed)
# Writes only under step08d_scientific_audit/. Never invokes Step 8 `all` (it would rewrite historical Step 8 artifacts).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"; cd "$HERE"
PY="$ROOT/.venv/bin/python"; export PYTHONDONTWRITEBYTECODE=1
case "${1:-}" in
  audit) "$PY" integrity/integrity8d.py check; "$PY" integrity/integrity8d.py verify-historical; "$PY" integrity/integrity8d.py fingerprints ;;
  uniqueness) taskset -c 0-21 "$PY" uniqueness/uniq8d.py run --jobs 14; "$PY" uniqueness/uniq8d.py tables ;;
  uniq-tables) "$PY" uniqueness/uniq8d.py tables ;;
  derived) "$PY" scalability/scal8d.py; "$PY" preservation/preservation8d.py; "$PY" statistics/stat8d.py; "$PY" pareto/pareto8d.py
           "$PY" partition/part8d.py; "$PY" q8/q8d.py ;;
  publication) (cd publication && "$PY" build_pub8d.py && for l in EN PT; do for i in 1 2; do
                 pdflatex -interaction=nonstopmode -halt-on-error schemalens_tsdb_revised_${l}_standalone.tex >/dev/null; done; echo "$l compiled"; done) ;;
  test) "$PY" -m pytest tests -q -p no:cacheprovider ;;
  all) "$PY" integrity/integrity8d.py check; "$0" audit; "$0" uniq-tables; "$0" derived; "$0" publication; "$0" test
       "$PY" integrity/integrity8d.py after ;;
  *) echo "usage: $0 audit|uniqueness|uniq-tables|derived|publication|test|all"; exit 2 ;;
esac
