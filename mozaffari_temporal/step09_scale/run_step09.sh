#!/usr/bin/env bash
# Review item 6 - arm A at SF2_H and SF4_H (re-entrant)
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
exec ../../.venv/bin/python run09.py all
