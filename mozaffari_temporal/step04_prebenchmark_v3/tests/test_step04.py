"""Step 04 tests: frozen Stage 7/8 v1 integrity, determinism, firewall, documented v1 defect, diagnostics A/B and the C6-R ablation.

    .venv/bin/python -m pytest mozaffari_temporal/step04_prebenchmark_v3/tests -q
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

S4 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S4))
VAR = ['SL_mix_W1', 'SL_mix_W2', 'SL_mix_W3', 'SL_mix_W4', 'SL_mix_W5', 'SL_unica']
J = lambda p: json.loads((S4 / p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_t01_frozen_v1_verifies_and_adapter_is_the_frozen_one():
    import run04
    for v in VAR:
        assert run04.verify(v)
        inp = J(f'outputs/{v}/prebenchmark/00_input_hashes.json')
        k = next(x for x in inp if x.endswith('step04_prebenchmark_v3/adapter_mzf.py'))
        assert sha(S4 / 'adapter_mzf.py') == inp[k]


def test_t02_fresh_process_rerun_was_byte_identical():
    for v in VAR:
        fz = J(f'outputs/{v}/prebenchmark/FROZEN.sha256')
        assert fz['determinism_rerun_fresh_process'] == fz['stage7_8_outputs']


def test_t03_firewall_no_measured_input():
    import re
    bad = re.compile(r'latenc|p95|raw_reads|method_eval|step06_measurement|reported', re.I)
    for d in ['outputs', 'diagnostics/A', 'diagnostics/B', 'diagnostics/B_C6R_v2']:
        for m in (S4 / d).rglob('12_frozen_manifest.json'):
            man = json.loads(m.read_text())
            assert man['selection_uses_measured_results'] is False and man['latency_files_read'] == []
            assert not [f for f in man['files_opened_under_firewall'] if not f.endswith('.py') and bad.search(f)]


def test_t04_documented_v1_defect_and_option_effects():
    assert J('outputs/SL_mix_W1/prebenchmark/12_frozen_manifest.json')['hbench_ids'] == []        # v1: zero-frequency U2 empties W1
    for v in VAR:
        assert J(f'diagnostics/B/{v}/06_complete_deployments.json')['complete'] == 1
    assert J('diagnostics/A/SL_mix_W5/06_complete_deployments.json')['complete'] == 0              # A alone: W5 has no canonical source
    w5 = J('diagnostics/B/SL_mix_W5/09_hbench_v3.json')[0]
    names = J('diagnostics/B/SL_mix_W5/TABLES.json')
    assert all('archive' in names[t]['name'] or names[t]['name'].endswith('_base') for t in w5['tables'])


def test_t05_c6r_frozen_and_ablation_result():
    assert sha(S4.parent / 'step03_schemalens_stages1_6/C6R_DEFINITION.json') == '172e4c2f67474b955335805f2ca5e78a235c6a76fadd3580cb9191ffa1644451'
    s = J('diagnostics/SUMMARY_B_C6R_v2.json'); b = J('diagnostics/SUMMARY.json')
    for v in VAR:
        base = [h['id'] for h in b[f'B/{v}']['hbench']]; abl = [h['id'] for h in s[f'B_C6R_v2/{v}']['hbench']]
        assert abl[0] == base[0]                                                                    # rank 1 unchanged everywhere
        assert (abl != base) == (v in ('SL_mix_W2', 'SL_mix_W3', 'SL_mix_W4', 'SL_unica'))


def test_t06_preregistration_precedes_every_measurement():
    pr = S4.parent / 'step05_mozaffari_space/PREREGISTRATION_MZF.json'
    assert pr.exists() and (S4 / 'PREREGISTRATION_MZF_DRAFT.json').exists()
    raw = [f.stat().st_mtime for f in (S4.parent / 'step06_measurement').rglob('*.jsonl.gz')] if (S4.parent / 'step06_measurement').exists() else []
    assert not raw or pr.stat().st_mtime < min(raw)


def test_t07_v2_frozen_verified_and_v1_superseded():
    import run04_v2
    for v in VAR:
        assert run04_v2.verify(v)
        fz = J(f'outputs_v2/{v}/prebenchmark/FROZEN.sha256')
        assert fz['determinism_rerun_fresh_process'] == fz['stage7_8_outputs']
        assert (S4 / f'outputs/{v}/SUPERSEDED_BEFORE_MEASUREMENT.txt').exists()
        assert J(f'outputs_v2/{v}/prebenchmark/12_frozen_manifest.json')['hbench_ids'] == J(f'diagnostics/B/{v}/12_frozen_manifest.json')['hbench_ids']
