"""Step 01 tests: official validation, scaling rules (positive and negative cases), nesting, statistics, firewall, preflight.

    .venv/bin/python -m pytest mozaffari_temporal/step01_dataset/tests -q
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

S1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S1))
import lib01 as L  # noqa: E402

J = lambda n: json.loads((S1 / n).read_text())


def test_t01_official_counts_and_chained_md5():
    v = J('VALIDATION.json')
    assert v['ALL_PASS'] and v['total_records'] == 3919015
    assert {t: r['records'] for t, r in v['tables'].items()} == {'employees': 300024, 'departments': 9, 'dept_manager': 24, 'dept_emp': 331603,
                                                                  'titles': 443308, 'salaries': 2844047}


def test_t02_chained_md5_detects_a_single_change():
    rows = [(10001, 'd005', '1986-06-26', '9999-01-01'), (10002, 'd007', '1996-08-03', '9999-01-01')]
    a = L.chained_md5(rows, 'dept_emp'); b = L.chained_md5([rows[0], (10002, 'd007', '1996-08-04', '9999-01-01')], 'dept_emp')
    assert a != b and a == L.chained_md5(list(reversed(rows)), 'dept_emp')       # order-normalised, content-sensitive


def test_t03_horizontal_rule_shift_and_sentinel_closure():
    assert L.h_dates('1986-06-26', '1987-06-26', 0, 4) == ('1986-06-26', '1987-06-26')
    import datetime as dt
    f, t = L.h_dates('1986-06-26', '9999-01-01', 1, 4)
    assert f == (dt.date(1986, 6, 26) + dt.timedelta(days=L.DELTA_DAYS)).isoformat()          # shift in days (leap days included)
    assert t == (L.EPOCH + dt.timedelta(days=2 * L.DELTA_DAYS)).isoformat() == '2020-12-31'     # closed at the end of block 1
    assert L.h_dates('1986-06-26', '9999-01-01', 3, 4)[1] == '9999-01-01'           # last copy stays current
    assert L.DELTA_DAYS == 6574


def test_t04_vertical_rule_new_ids_same_timestamps():
    rows = [(10001, 'd005', '1986-06-26', '9999-01-01')]
    out = list(L.scaled('dept_emp', rows, 'vertical', 3))
    assert out == [(10001, 'd005', '1986-06-26', '9999-01-01'), (1010001, 'd005_v1', '1986-06-26', '9999-01-01'), (2010001, 'd005_v2', '1986-06-26', '9999-01-01')]


def test_t05_scale_manifest_counts_are_exact_multiples():
    m = J('SCALE_MANIFEST.json')['scales']; base = m['SF1']['tables']
    for name, s in m.items():
        for t, r in s['tables'].items():
            assert r['rows'] == base[t]['rows'] * s['factor'], (name, t)
    assert m['SF10_V']['total_records'] == m['SF10_H']['total_records'] == 39190150


def test_t06_nesting_and_disjointness():
    n = J('NESTING_AND_DISJOINTNESS.json')
    assert n['ALL_PASS'] and len(n['nesting']) == 16
    assert all(c['inside_block'] for v in n['disjointness'].values() if 'copies' in v for c in v['copies'])


def test_t07_negative_nesting_without_sentinel_rule_fails():
    """Negative case: the last copy of SF2 is NOT byte-identical to copy 1 of SF4 (open vs closed interval), so plain equality fails."""
    rows = [(10001, 'd005', '1986-06-26', '9999-01-01')]
    assert list(L.scaled('dept_emp', rows, 'horizontal', 2, [1])) != list(L.scaled('dept_emp', rows, 'horizontal', 4, [1]))


def test_t08_statistics_match_their_data_characteristics_after_rounding():
    rows = list(csv.DictReader((S1 / 'TABLE_III_CHECK.csv').open()))
    assert len(rows) == 6 and all(r['agrees_after_rounding'] == 'True' for r in rows)
    st = J('STAGE2_STATISTICS.json')
    assert round(st['SF1']['Works']['RC(Departments->Employees)']) == 36845
    assert st['SF1']['Works']['dept_partition_with_employee_copies']['rows_max'] > 50000      # partition-size risk (Eq. 18 in Step 03)


def test_t09_horizontal_scaling_raises_relationship_TI_vertical_does_not():
    st = J('STAGE2_STATISTICS.json')
    for k in (2, 4, 6, 8, 10):
        assert abs(st[f'SF{k}_H']['Works']['TI(relationship)'] - k * st['SF1']['Works']['TI(relationship)']) < 1e-9
    assert st['SF10_V']['Works']['TI(relationship)'] == st['SF1']['Works']['TI(relationship)']
    assert st['SF10_V']['Departments']['n'] == 90 and st['SF10_H']['Departments']['n'] == 9


def test_t10_preflight_recorded_and_firewall():
    p = J('DISK_PREFLIGHT.json')
    assert 'all_scales_fit_16' in p and p['rows']
    for f in S1.rglob('*.py'):
        if 'tests' not in f.parts:
            assert 'source/reported' not in f.read_text() and 'reported_results' not in f.read_text(), f
