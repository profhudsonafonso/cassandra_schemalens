"""Step 00 tests (offline): contract evidence, untouched clone, reproduction of their schema choices, reported values, firewall.

    .venv/bin/python -m pytest mozaffari_temporal/step00_contract/tests -q
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

S0 = Path(__file__).resolve().parents[1]
MT = S0.parent
MZF = MT / 'source/mzf_code'
C = json.loads((S0 / 'MZF_CONTRACT.json').read_text())
STATUSES = {'EVIDENCED', 'DIVERGENT', 'INFERRED', 'UNKNOWN'}


def fields(d, path=''):
    if isinstance(d, dict) and 'status' in d and 'evidence' in d:
        yield path, d
    elif isinstance(d, dict):
        for k, v in d.items():
            yield from fields(v, f'{path}.{k}')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ contract
def test_t01_every_field_has_status_and_evidence():
    fs = list(fields({k: v for k, v in C.items() if k != 'GATE_ITEMS'}))
    assert len(fs) >= 30
    for path, f in fs:
        assert f['status'] in STATUSES, path
        assert f['evidence'] and all(isinstance(e, str) and e for e in f['evidence']), path
        if f['status'] in ('DIVERGENT', 'INFERRED'):
            assert f.get('note'), path                                  # a divergence/inference must be explained


def test_t01b_unknown_fields_are_gate_items():
    unknown = {p for p, f in fields(C) if f['status'] == 'UNKNOWN'}
    assert unknown >= {'.executed_schema_ddl', '.baselines_REF_DEN', '.repetitions', '.space_measurement', '.scaling'}
    assert {g['id'] for g in C['GATE_ITEMS']} >= {'G1', 'G2', 'G3', 'G5', 'G7'}


# ------------------------------------------------------------------ clone integrity
def test_t02_clone_commit_and_files_unchanged_and_read_only():
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=MZF, capture_output=True, text=True).stdout.strip()
    assert head == C['code']['value']['commit']
    assert subprocess.run(['git', 'status', '--porcelain'], cwd=MZF, capture_output=True, text=True).stdout == ''
    for rel, h in C['code']['value']['files_sha256'].items():
        assert sha(MZF / rel) == h, rel
    assert not os.access(MZF / 'experiments/Employee/queries/W1_QueryPlans.py', os.W_OK)
    assert sha(MT / 'source/mozaffari2026_tkde.pdf') == C['paper']['value']['pdf_sha256']


# ------------------------------------------------------------------ their schema choices (from their unmodified code)
def test_t03_their_code_reproduces_paper_schema_choices():
    sel = C['selected_schemas_by_their_code']['value']
    den = {w: sum(v == 'Denorm_all' for v in sel[w]['decisions'].values()) for w in ('W1', 'W2', 'W3', 'W4')}
    assert den == {'W1': 4, 'W2': 3, 'W3': 2, 'W4': 1}                  # paper p.4905: W2 three of four, W4 one of four
    assert sel['W5']['status'] == 'ERROR' and 'KeyError' in sel['W5']['error']   # published W5 file: key-case bug
    assert sum(v == 'Denorm_all' for v in sel['W5_keycase_normalised_DIAGNOSTIC']['decisions'].values()) == 0


def test_t03b_cost_rule_ties_go_to_referencing():
    for w, s in C['selected_schemas_by_their_code']['value'].items():
        for k, c in (s['costs'] or {}).items():
            rel, direction = k.split(' ', 1)
            dec = [v for d, v in s['decisions'].items() if d.split(' ')[0].rstrip('2') == rel and d.split(' ')[1].startswith(direction.split('->')[0] + '->')]
            assert dec and (dec[0] == 'Ref') == (c['den_cost'] >= c['ref_cost']), (w, k)


def test_t04_data_characteristics_equal_table_iii():
    rep = [r for r in csv.DictReader((MT / 'source/reported/reported_results.csv').open()) if r['figure_or_table'] == 'Table III' and r['dataset'] == 'Employee']
    dc = C['data_characteristics']['value']
    m = {'Works (Employees,Departments)': 'RC(Employees->Departments, Works)', 'Works (Departments,Employees)': 'RC(Departments->Employees, Works)',
         'Manages (Employees,Departments)': 'RC(Employees->Departments, Manages)', 'Manages (Departments,Employees)': 'RC(Departments->Employees, Manages)'}
    assert len(rep) == 4 and all(float(r['value']) == dc[m[r['scenario']]] for r in rep)


# ------------------------------------------------------------------ mixes
def test_t05_executed_mixes_sum_to_100_and_q3_q4_swap_is_detected():
    ex = C['mixes']['executed_counts_per_100']['value']; fr = C['mixes']['model_input_frequencies']['value']
    split = {'W1': 100, 'W2': 80, 'W3': 50, 'W4': 20, 'W5': 0}
    for w, c in ex.items():
        assert sum(c.values()) == 100 and sum(v for k, v in c.items() if k.startswith('Q')) == split[w]
    for w in ('W1', 'W2', 'W3', 'W4'):
        f = {k.lower(): v for k, v in fr[w].items()}
        assert round(f['q_works_departments'] * 100) == ex[w]['Q1'] and round(f['q_manages_departments'] * 100) == ex[w]['Q2']
        assert round(f['q_works_employees'] * 100) == ex[w]['Q3'] and round(f['q_manages_employees'] * 100) == ex[w]['Q4']   # swap: Works_Employees is Q4 semantics
    assert C['mixes']['executed_counts_per_100']['status'] == 'DIVERGENT'


def test_t05b_negative_unswapped_mapping_does_not_match_code():
    ex = C['mixes']['executed_counts_per_100']['value']; fr = C['mixes']['model_input_frequencies']['value']
    mism = [w for w in ('W1', 'W2', 'W3', 'W4') if round(fr[w]['q_Works_Employees'] * 100) != ex[w]['Q4']]
    assert mism == ['W1', 'W2', 'W3', 'W4']                                  # the semantic mapping never matches the scripts


# ------------------------------------------------------------------ reported numbers and firewall
def test_t06_reported_results_transcribed_with_reading_labels():
    rows = list(csv.DictReader((MT / 'source/reported/reported_results.csv').open()))
    f7 = {(r['scenario'], r['approach']): float(r['value']) for r in rows if r['figure_or_table'] == 'Fig. 7b'}
    assert len(f7) == 15 and f7[('W1', 'Ref')] == 6752.03 and f7[('W5', 'Den')] == 6912.15
    assert {r['reading'] for r in rows} <= {'EXACT_TABLE', 'APPROX_PLOT_READING (+-0.3 s)', 'NOT_LEGIBLE_AS_NUMBERS'}
    assert all(r['reading'].startswith('APPROX') for r in rows if r['figure_or_table'] == 'Fig. 12')


FIREWALL = re.compile(r'source[/\\]reported|reported_results')


def firewall_violations(root):
    bad = []
    for p in root.rglob('*'):
        # tests/ are excluded: they only assert the ABSENCE of these strings in the code they check (fixed in Step 03)
        if p.suffix in ('.py', '.sh', '.ipynb') and p.is_file() and not any(x in p.parts for x in ('step00_contract', 'step07_analysis', 'mzf_code', '.venv_mzf', 'tests')):
            if FIREWALL.search(p.read_text(errors='ignore')):
                bad.append(str(p))
    return bad


def test_t07_firewall_no_code_outside_step00_step07_reads_reported(tmp_path):
    assert firewall_violations(MT) == []
    bad = tmp_path / 'step03_x'; bad.mkdir(); (bad / 'leak.py').write_text("open('source/reported/reported_results.csv')")
    assert firewall_violations(tmp_path) == [str(bad / 'leak.py')]           # negative case: a leak is detected


def test_t08_protected_hashes_unchanged():
    p = S0 / 'manifests/PROTECTED_HASHES_AFTER.json'
    if not p.exists():
        pytest.skip('AFTER snapshot is taken at the end of the step')
    a = json.loads(p.read_text())
    assert a['comparison']['identical'], a['comparison']['changed']
    b = json.loads((S0 / 'manifests/PROTECTED_HASHES_BEFORE.json').read_text())
    assert b['comparison_with_step08d_reference']['changed'] == {}
