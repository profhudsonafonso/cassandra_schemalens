#!/usr/bin/env bash
# Step 00 (Mozaffari et al. 2026 x SchemaLens, Employee): contract and their code. Offline; no Cassandra.
#   ./run_step00.sh notebook   run THEIR unmodified notebook cells on the Employee inputs (W1-W5) -> outputs/<Wi>/
#   ./run_step00.sh contract   build MZF_CONTRACT.json (evidence per field)
#   ./run_step00.sh manifest   STEP00_IO_SHA256.json + PROTECTED_HASHES_AFTER.json (BEFORE is taken once, never overwritten)
#   ./run_step00.sh test       Step 00 tests
#   ./run_step00.sh verify     ../../reproduce.sh verify (4 V3 freezes)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; MT="$(cd "$HERE/.." && pwd)"; ROOT="$(cd "$MT/.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
case "${1:-}" in
  notebook) cd "$MT" && .venv_mzf/bin/python step00_contract/run_mzf_notebook.py ;;
  contract) cd "$MT" && .venv_mzf/bin/python step00_contract/build_contract.py ;;
  manifest) cd "$MT" && "$ROOT/.venv/bin/python" step00_contract/manifest00.py io && "$ROOT/.venv/bin/python" step00_contract/manifest00.py after ;;
  test) cd "$ROOT" && .venv/bin/python -m pytest mozaffari_temporal/step00_contract/tests -q -p no:cacheprovider ;;
  verify) cd "$ROOT" && ./reproduce.sh verify ;;
  *) echo "usage: $0 notebook|contract|manifest|test|verify"; exit 2 ;;
esac
