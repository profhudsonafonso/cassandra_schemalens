#!/bin/bash
# FASE A1 preparation (no measurement): validate Step 10 S2 keyspaces, load 18 new S2 variants, cross-check vs Step 6, copy oracle.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
SL=~/sl_painel/sl_status.py
python3 $SL set --state running --phase "A1 preparação S2" --progress 0.05 --msg "validando keyspaces S2 do Step 10 (8 variantes)" >/dev/null || true
$PY code/run12.py validate-reused
python3 $SL set --state running --phase "A1 preparação S2" --progress 0.15 --msg "carregando as 18 variantes novas do S2 (validação exaustiva)" >/dev/null || true
$PY code/run12.py load
python3 $SL set --state running --phase "A1 preparação S2" --progress 0.85 --msg "conferindo as 18 cargas novas contra o Step 6" >/dev/null || true
$PY code/run12.py crosscheck-new
$PY code/run12.py oracle-copy
echo A1_PREP_DONE
