"""Step 03 tests: unmodified V9 stages, determinism, activation/specification/route properties, mechanism liveness, firewall.

    .venv/bin/python -m pytest mozaffari_temporal/step03_schemalens_stages1_6/tests -q
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

S3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S3))
import sl9_adapter as A  # noqa: E402

J = lambda n: json.loads((S3 / n).read_text())
rows = lambda n: list(csv.DictReader((S3 / n).open()))


def test_t01_v9_sources_unchanged_and_committed():
    det = J('DETERMINISM.json')
    for name, h in det['v9_source_sha256'].items():
        assert hashlib.sha256((A.V9SRC / name).read_bytes()).hexdigest() == h
    out = subprocess.run(['git', 'status', '--porcelain', str(A.V9SRC)], cwd=A.REPO, capture_output=True, text=True).stdout
    assert out == ''                                                         # tracked and unmodified


def test_t02_deterministic():
    d = J('DETERMINISM.json')
    assert d['P_identical'] and d['C_identical'] and d['activation_identical']


def test_t03_catalog_parameters_as_in_the_article():
    p = yaml.safe_load((A.V9SRC / 'catalog.yaml').read_text())['parameters']
    assert p == {'beta2_bytes': 64, 'lambda2_rows': 25, 'k3_copies': 2, 'theta3_ratio': 0.05, 'rho7_ratio': 4, 'beta8_bytes': 64}


def test_t04_activation_follows_evidence():
    act = {(r['op'], r['mix']): set(r['active_families'].split('+')) for r in rows('ACTIVATION_TABLE.csv')}
    for m in A.MIXES:
        assert 'C2' not in act[('Q1', m)]                                   # ~36845 rows > lambda2 = 25
        assert act[('U1', m)] == {'C0'} and act[('U2', m)] == {'C0'}
    assert 'C3' not in act[('Q3', 'W1')] and 'C3' not in act[('Q4', 'W1')]  # no update -> nothing volatile
    assert all('C3' in act[(q, m)] for q in ('Q3', 'Q4') for m in ('W2', 'W3', 'W4'))
    assert 'C3' not in act[('Q3', 'W5')]                                    # read frequency 0 -> theta3 fails


def test_t05_consolidation():
    c = J('CONSOLIDATION.json')
    assert c['P_size'] == 16 and c['C_size'] == 11 and abs(c['CCR'] - (1 - 11 / 16)) < 1e-12
    assert all(f['redundancy'] <= 0.5 for f in c['fusions'])
    assert set(c['dead_tables']) == {'C002', 'C005', 'C009'}
    assert c['VSF'].startswith('UNKNOWN')


def test_t06_writeplans_and_catalog_gap_1():
    wp = rows('WRITEPLANS.csv')
    u2_bad = {r['table'] for r in wp if r['op'] == 'U2' and r['maintainable'] == 'False'}
    assert u2_bad == {'C004', 'C008'}
    assert {r['table'] for r in wp if r['op'] == 'U1'} == {'C011'}
    assert 'CATALOG_GAP-1' in (S3 / 'DECISION_LOG.md').read_text()


def test_t07_q1_route_and_partition_guard():
    qp = [r for r in rows('QUERYPLANS.csv') if r['op'] == 'Q1']
    assert len(qp) == 1 and qp[0]['main_table'] == 'C001' and float(qp[0]['cql_requests']) == 1.0
    risk = {r['table']: r for r in rows('PARTITION_RISK.csv')}
    assert int(risk['C001']['max_partition_rows_SF1']) == 85707 and risk['C001']['risk_SF10_H'] == 'OK'
    assert float(risk['C001']['max_partition_MB_SF10_H']) < 100


def test_t08_mechanism_is_live_negative_case():
    F, R, S = A.load_v9()
    _, act, P, C, _ = S.generate({'write_exposure': False})
    fams = {f for m in act.values() for a in m.values() for f in a['active']}
    assert 'C3' not in fams                                                  # neutralising write exposure removes C3
    _, act0, _, _, _ = S.generate()
    assert 'C3' in {f for m in act0.values() for a in m.values() for f in a['active']}


def test_t09_firewall_and_no_stage7():
    for f in S3.rglob('*.py'):
        if 'tests' not in f.parts:
            t = f.read_text()
            assert 'source/reported' not in t and 'reported_results' not in t and 'raw_latencies' not in t and 'step06_measurement' not in t, f
    # decisions and the frozen C6-R definition predate every Stage 7/8 artefact (GATE 03 rule)
    s7 = [p.stat().st_mtime for p in (S3.parent / 'step04_prebenchmark_v3').rglob('00_input_hashes.json')]
    if s7:
        assert (S3 / 'C6R_DEFINITION.json').stat().st_mtime < min(s7)
        assert '172e4c2f67474b955335805f2ca5e78a235c6a76fadd3580cb9191ffa1644451' in (S3 / 'DECISION_LOG.md').read_text()
