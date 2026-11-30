"""Step 02 tests: workload/mixes/sequences and the stateful oracle (mandatory cases of the prompt), positive and negative.

    .venv/bin/python -m pytest mozaffari_temporal/step02_workload_oracle/tests -q
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

import pytest

S2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S2))
import oracle02 as O  # noqa: E402

J = lambda n: json.loads((S2 / n).read_text())


@pytest.fixture(scope='module')
def sf1():
    return O.Oracle('SF1')


@pytest.fixture(scope='module')
def sf2h():
    return O.Oracle('SF2_H')


# ------------------------------------------------------------------ workload and mixes
def test_w01_mix_counts_follow_model_semantics_and_paper_split():
    m = J('MIXES.json')['mixes']
    assert {w: x['read_update_split'] for w, x in m.items()} == {'W1': '100/0', 'W2': '80/20', 'W3': '50/50', 'W4': '20/80', 'W5': '0/100'}
    assert m['W2']['count_per_100'] == {'Q1': 14, 'Q2': 18, 'Q3': 22, 'Q4': 26, 'U1': 15, 'U2': 5}        # Q3 = q_Manages_Employees (G3)
    assert all(abs(sum(x['f_m_normalised'].values()) - 1) < 1e-12 for x in m.values())


def test_w02_sequences_deterministic_paired_and_complete():
    s = J('SEQUENCES.json'); m = J('MIXES.json')['mixes']
    for scale, mixes in s['sequences'].items():
        for w, runs in mixes.items():
            assert len(runs) == 10
            for r in runs:
                assert Counter(x['op'] for x in r) == Counter({k: v for k, v in m[w]['count_per_100'].items() if v})
    rng = random.Random(f"{s['seed']}|SF1|W3|0"); ops = [o for o in ('Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2') for _ in range(m['W3']['count_per_100'][o])]
    rng.shuffle(ops)
    assert [x['op'] for x in s['sequences']['SF1']['W3'][0]] == ops                                  # regenerable from the declared rule


def test_w03_parameter_domains():
    s = J('SEQUENCES.json')['sequences']['SF1']; o = O.Oracle.__new__(O.Oracle)
    managers = {r[0] for r in O.sf1('dept_manager')}
    for runs in s.values():
        for r in runs:
            for x in r:
                if x['op'] == 'Q3':
                    assert x['emp_no'] in managers
                if x['op'] == 'U1':
                    assert 1000 <= x['salary'] <= 100000 and (x['from_date'], x['to_date']) == ('1999-06-01', '2000-05-31')
    u1 = {x['emp_no'] for runs in s.values() for r in runs for x in r if x['op'] == 'U1'}
    assert len(u1 - managers) > 0                                                                    # U1 over ALL employees (G4), not managers only


# ------------------------------------------------------------------ oracle: mandatory cases
def test_o01_large_and_small_department(sf1):
    sizes = {d: len(sf1.answer({'op': 'Q1', 'dept_no': d})) for d in sf1.dept_name}
    big, small = max(sizes, key=sizes.get), min(sizes, key=sizes.get)
    raw = Counter(r[1] for r in O.sf1('dept_emp'))                                              # independent count from the source rows
    assert sizes == dict(raw) and big == max(raw, key=raw.get) and sizes[small] == min(raw.values()) and sum(sizes.values()) == 331603
    assert all(len(r) == 4 for r in sf1.answer({'op': 'Q1', 'dept_no': small}))


def test_o02_employee_who_left_and_came_back(sf2h):
    a = sf2h.answer({'op': 'Q4', 'emp_no': 10001})
    assert len(a) == 2 and a[0][2] < a[1][1]                                                      # two works intervals with a gap (block 0 closed, block 1 current)


def test_o03_manager_with_several_mandates(sf1, sf2h):
    multi = [e for e in {r[0] for r in O.sf1('dept_manager')}]
    assert all(len(sf1.answer({'op': 'Q3', 'emp_no': e})) == 1 for e in multi)                    # SF1: one mandate each
    assert all(len(sf2h.answer({'op': 'Q3', 'emp_no': e})) == 2 for e in multi)                   # SF2_H: two mandates (horizontal copies)
    assert len(sf2h.answer({'op': 'Q2', 'dept_no': 'd004'})) == 2 * len(sf1.answer({'op': 'Q2', 'dept_no': 'd004'}))


def test_o04_read_immediately_after_U1():
    o = O.Oracle('SF1'); before = o.answer({'op': 'Q4', 'emp_no': 10001}); s0 = o.salaries(10001)
    o.apply({'op': 'U1', 'emp_no': 10001, 'salary': 12345, 'from_date': '1999-06-01', 'to_date': '2000-05-31'})
    assert o.answer({'op': 'Q4', 'emp_no': 10001}) == before                                     # no query returns salaries
    assert o.salaries(10001) == s0 | {(12345, '1999-06-01', '2000-05-31')}                       # state check used after a run
    o.apply({'op': 'U1', 'emp_no': 10001, 'salary': 12345, 'from_date': '1999-06-01', 'to_date': '2000-05-31'})
    assert len(o.salaries(10001)) == len(s0) + 1                                                  # set semantics


def test_o05_read_immediately_after_U2():
    o = O.Oracle('SF1'); emp = 10001; d = o.rel['works'][1][emp][0][0]
    other = next(x for x in o.dept_name if x != d); old_other = o.dept_name[other]
    o.apply({'op': 'U2', 'dept_no': d, 'dept_name': 'NEWNAME123'})
    assert all(r[0] == 'NEWNAME123' for r in o.answer({'op': 'Q4', 'emp_no': emp}))
    assert o.dept_name[other] == old_other


def test_o06_replay_applies_updates_in_sequence_order():
    o = O.Oracle('SF1')
    seq = [{'op': 'Q4', 'emp_no': 10001}, {'op': 'U2', 'dept_no': 'd005', 'dept_name': 'ZZZ'}, {'op': 'Q4', 'emp_no': 10001}]
    out = list(o.replay(seq))
    assert out[0][1][0][0] == 'Development' and out[1][1] is None and out[2][1][0][0] == 'ZZZ'


def test_o07_negative_wrong_answers_and_bad_updates_are_rejected(sf1):
    good = sf1.answer({'op': 'Q4', 'emp_no': 10001})
    bad = tuple((n + 'x', f, t) for n, f, t in good)
    assert bad != good and O.digest(bad) != O.digest(good)
    with pytest.raises(KeyError):
        O.Oracle.apply(sf1, {'op': 'U2', 'dept_no': 'd999', 'dept_name': 'X'})
    with pytest.raises(ValueError):
        sf1.answer({'op': 'U1'})


def test_o08_vertical_copies_are_independent_companies():
    o = O.Oracle('SF10_V')
    n005 = sum(1 for r in O.sf1('dept_emp') if r[1] == 'd005')
    assert len(o.dept_name) == 90 and len(o.answer({'op': 'Q1', 'dept_no': 'd005_v3'})) == n005
    assert {r[0] for r in o.answer({'op': 'Q4', 'emp_no': 3010001})} == {'Development'}           # copy 3 of employee 10001


def test_o09_firewall():
    for f in S2.rglob('*.py'):
        if 'tests' not in f.parts:
            assert 'source/reported' not in f.read_text() and 'reported_results' not in f.read_text(), f
