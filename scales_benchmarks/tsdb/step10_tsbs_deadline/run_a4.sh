#!/usr/bin/env bash
# FASE A4 chain (machine A): load S2 (Step 6 loader + exhaustive validation) -> S2 campaign under the frozen protocol. Re-entrant.
set -euo pipefail
cd "$(dirname "$0")"; P=../../../.venv/bin/python
$P code/run10.py load --scale S2 --tag d10a02 >> load_S2.log 2>&1
$P code/run10.py measure --scale S2 --tag d10a02 --rounds 6 --deadline 60 --reps 5 --cohorts natural,aligned --run S2 --freeze "$(pwd)/PROTOCOL_TSBS_DL_FREEZE.json" >> runs_S2.log 2>&1
echo A4_CHAIN_DONE >> runs_S2.log
