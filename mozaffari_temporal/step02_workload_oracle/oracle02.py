"""Step 02 - stateful, layout-independent oracle for Q1-Q4 / U1-U2 (computed from the source rows of a scale; no Cassandra).

    o = Oracle('SF1'); o.answer({'op': 'Q1', 'dept_no': 'd005'}); o.apply({'op': 'U2', 'dept_no': 'd005', 'dept_name': 'X'})
    for op, expected in o.replay(sequence): ...        # expected answer of every read AFTER all earlier updates of the sequence
Answers are canonical sorted tuples (multiset semantics; no row identity is returned by Q1-Q4). U1 follows set semantics
(set<frozen<UDT>>): adding an identical (salary, from, to) twice is a no-op. State checks: salaries(emp) and dept_name(dept)
after a sequence, for post-run verification of every stored copy (Step 06).
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
sys.path.insert(0, str(MT / 'step01_dataset'))
import lib01 as L  # noqa: E402

_SF1 = {}


def sf1(t):
    if t not in _SF1:
        _SF1[t] = L.parse_table(t)
    return _SF1[t]


def mode_k(scale):
    return ('horizontal', 1) if scale == 'SF1' else (('horizontal' if scale.endswith('_H') else 'vertical'), int(scale[2:].split('_')[0]))


class Oracle:
    def __init__(self, scale):
        self.scale = scale; m, k = self.mk = mode_k(scale)
        self.dept_name = {d: n for d, n in L.scaled('departments', sf1('departments'), m, k)}
        self.name = {e: (fn, ln) for e, _b, fn, ln, _g, _h in L.scaled('employees', sf1('employees'), m, k)}
        self.rel = {}
        for rel, tab in (('works', 'dept_emp'), ('manages', 'dept_manager')):
            by_d, by_e = defaultdict(list), defaultdict(list)
            for e, d, f, t in L.scaled(tab, sf1(tab), m, k):
                by_d[d].append((e, f, t)); by_e[e].append((d, f, t))
            self.rel[rel] = (by_d, by_e)
        self.added = defaultdict(set)

    # -------------------------------------------------------------- reads
    def answer(self, x):
        op = x['op']
        if op in ('Q1', 'Q2'):
            by_d, _ = self.rel['works' if op == 'Q1' else 'manages']
            return tuple(sorted((*self.name[e], f, t) for e, f, t in by_d.get(x['dept_no'], [])))
        if op in ('Q3', 'Q4'):
            _, by_e = self.rel['manages' if op == 'Q3' else 'works']
            return tuple(sorted((self.dept_name[d], f, t) for d, f, t in by_e.get(x['emp_no'], [])))
        raise ValueError(op)

    # -------------------------------------------------------------- updates
    def apply(self, x):
        if x['op'] == 'U1':
            self.added[x['emp_no']].add((x['salary'], x['from_date'], x['to_date']))
        elif x['op'] == 'U2':
            if x['dept_no'] not in self.dept_name:
                raise KeyError(x['dept_no'])
            self.dept_name[x['dept_no']] = x['dept_name']
        else:
            raise ValueError(x['op'])

    def replay(self, seq):
        for x in seq:
            if x['op'].startswith('Q'):
                yield x, self.answer(x)
            else:
                self.apply(x); yield x, None

    # -------------------------------------------------------------- state checks (post-run verification)
    def salaries(self, emp):
        m, k = self.mk
        base = {(s, f, t) for e, s, f, t in L.scaled('salaries', [r for r in sf1('salaries') if r[0] == self._sf1_emp(emp)], m, k) if e == emp}
        return base | self.added[emp]

    def _sf1_emp(self, emp):
        return emp % L.VOFF if self.mk[0] == 'vertical' else emp


def digest(ans):
    return hashlib.sha256(json.dumps(ans).encode()).hexdigest()[:16]
