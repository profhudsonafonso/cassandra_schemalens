#!/usr/bin/env bash
# Step 06 - autonomous measurement blocks (MOZAFFARI2026). Re-entrant: completed blocks are skipped (STATE.json).
BUDGET_HOURS=48          # wall-clock budget for Step 06 (PROMPT §0.4); edit here
set -euo pipefail
cd "$(dirname "$0")"
export BUDGET_HOURS PYTHONDONTWRITEBYTECODE=1
exec ../../.venv/bin/python run06.py all
