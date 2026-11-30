"""Step 01 library - Employees (datacharmer/test_db) without MySQL: dump parsing, official validation, TUML conversion,
vertical/horizontal scaling (paper §V-D, rules declared below), pre-benchmark statistics and disk projection. No latency.

Official validation = the test_db procedure (test_employees_md5.sql): record counts and the chained MD5
    crc_0 = '' ; crc_i = MD5(CONCAT_WS('#', crc_{i-1}, col_1, ..., col_n)) over the rows in the documented ORDER BY.

TUML conversion (contract MZF_CONTRACT.json; GATE00 decisions):
  Departments(dept_no, dept_name); Employees(emp_no, first_name, last_name, birth_date, gender, TimePoint = hire_date [INFERRED, the
  only instant attribute of the class {Dur=instantaneous, Freq=single}], salaries = {(salary, from, to)}, titles = {(title, from, to)});
  Works = dept_emp (emp, dept, from, to); Manages = dept_manager (emp, dept, from, to). Sentinel 9999-01-01 = current (kept, as in test_db).

Scaling (deterministic; no randomness, so no seed is involved):
  VERTICAL SFk: copies c = 0..k-1; copy c has emp_no + c*1_000_000 and dept_no + '_v<c>' (c >= 1); timestamps unchanged; each copy links
    its own employees to its own departments (k disjoint companies).
  HORIZONTAL SFk: copies c = 0..k-1 with the SAME ids; every validity timestamp (salaries/titles/dept_emp/dept_manager from/to) is shifted by
    c * DELTA_DAYS, DELTA = 1985-01-01 -> 2003-01-01 (6574 days, covers every non-sentinel date), so the blocks are subsequent and disjoint.
    The sentinel 9999-01-01 of copy c < k-1 is closed at the end of its block (1985-01-01 + (c+1)*DELTA) so that blocks do not overlap;
    only the last copy keeps open (current) intervals. Class attributes (names, birth_date, hire_date TimePoint) are not timestamps of
    validity and stay unchanged.
  NESTING: SFa is contained in SFb (a < b) record by record; in horizontal scaling copy a-1 of SFa differs from copy a-1 of SFb only by the
    sentinel closure (open in SFa, closed at the block end in SFb). Verified per copy with hashes.
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
TDB = MT / 'source/test_db'
SENTINEL = '9999-01-01'
EPOCH = dt.date(1985, 1, 1)
DELTA_DAYS = (dt.date(2003, 1, 1) - EPOCH).days            # 6574
VOFF = 1_000_000
DUMPS = {'employees': ['load_employees.dump'], 'departments': ['load_departments.dump'], 'dept_manager': ['load_dept_manager.dump'],
         'dept_emp': ['load_dept_emp.dump'], 'titles': ['load_titles.dump'], 'salaries': ['load_salaries1.dump', 'load_salaries2.dump', 'load_salaries3.dump']}
COLS = {'employees': ['emp_no', 'birth_date', 'first_name', 'last_name', 'gender', 'hire_date'], 'departments': ['dept_no', 'dept_name'],
        'dept_manager': ['emp_no', 'dept_no', 'from_date', 'to_date'], 'dept_emp': ['emp_no', 'dept_no', 'from_date', 'to_date'],
        'titles': ['emp_no', 'title', 'from_date', 'to_date'], 'salaries': ['emp_no', 'salary', 'from_date', 'to_date']}
# official checks (test_employees_md5.sql): order and column list of the chained MD5
CHECK = {'employees': (['emp_no'], ['emp_no', 'birth_date', 'first_name', 'last_name', 'gender', 'hire_date']),
         'departments': (['dept_no'], ['dept_no', 'dept_name']), 'dept_manager': (['dept_no', 'emp_no'], ['dept_no', 'emp_no', 'from_date', 'to_date']),
         'dept_emp': (['dept_no', 'emp_no'], ['dept_no', 'emp_no', 'from_date', 'to_date']), 'titles': (['emp_no', 'title', 'from_date'], ['emp_no', 'title', 'from_date', 'to_date']),
         'salaries': (['emp_no', 'from_date', 'to_date'], ['emp_no', 'salary', 'from_date', 'to_date'])}
TUPLE = re.compile(r"\(([^()]*)\)")
FIELD = re.compile(r"'((?:[^'\\]|\\.)*)'|(-?\d+)|(NULL)")


def parse_table(t):
    """Rows of one test_db table as tuples of strings (ints kept as int for emp_no/salary), in dump order."""
    rows = []
    for f in DUMPS[t]:
        txt = (TDB / f).read_text(encoding='utf-8')
        for m in TUPLE.finditer(txt):
            vals = []
            for s, n, nul in FIELD.findall(m.group(1)):
                vals.append(None if nul else int(n) if n else s.replace("\\'", "'"))
            if len(vals) == len(COLS[t]):
                rows.append(tuple(vals))
    return rows


def chained_md5(rows, t):
    order, cols = CHECK[t]; idx = {c: i for i, c in enumerate(COLS[t])}
    key = lambda r: tuple(r[idx[c]] for c in order)
    crc = ''
    for r in sorted(rows, key=key):
        crc = hashlib.md5('#'.join([crc] + [str(r[idx[c]]) for c in cols]).encode()).hexdigest()
    return crc


EXPECTED = {'employees': (300024, '4ec56ab5ba37218d187cf6ab09ce1aa1'), 'departments': (9, 'd1af5e170d2d1591d776d5638d71fc5f'),
            'dept_manager': (24, '8720e2f0853ac9096b689c14664f847e'), 'dept_emp': (331603, 'ccf6fe516f990bdaa49713fc478701b7'),
            'titles': (443308, 'bfa016c472df68e70a03facafa1bc0a8'), 'salaries': (2844047, 'fd220654e95aea1b169624ffe3fca934')}


def expected_from_file():
    """Re-read the expected values from test_employees_md5.sql (guards against a mistyped constant above)."""
    txt = (TDB / 'test_employees_md5.sql').read_text()
    return {m.group(1): (int(m.group(2)), m.group(4)) for m in re.finditer(r"\('(\w+)',\s*(\d+),\s*'([0-9a-f]+)',\s*'([0-9a-f]+)'\)", txt)}


# ------------------------------------------------------------------ scaling (pure functions of SF1 rows)
def shift(d, days):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=days)).isoformat()


def h_dates(frm, to, c, k):
    """Horizontal copy c of k: shift validity dates; close the sentinel of non-last copies at the block end."""
    off = c * DELTA_DAYS
    f2 = shift(frm, off)
    if to == SENTINEL:
        t2 = SENTINEL if c == k - 1 else (EPOCH + dt.timedelta(days=(c + 1) * DELTA_DAYS)).isoformat()
    else:
        t2 = shift(to, off)
    return f2, t2


def scaled(t, rows, mode, k, copies=None):
    """Generator of the rows of table t at scale (mode, k); copies restricts to a subset of copy indices (nesting checks)."""
    idx = {c: i for i, c in enumerate(COLS[t])}
    for c in (copies if copies is not None else range(k)):
        for r in rows:
            r = list(r)
            if mode == 'vertical' and c > 0:
                if 'emp_no' in idx:
                    r[idx['emp_no']] += c * VOFF
                if 'dept_no' in idx:
                    r[idx['dept_no']] = f"{r[idx['dept_no']]}_v{c}"
            if mode == 'horizontal' and 'from_date' in idx:
                r[idx['from_date']], r[idx['to_date']] = h_dates(r[idx['from_date']], r[idx['to_date']], c, k)
            yield tuple(r)


def stream_sha(it):
    h = hashlib.sha256(); n = 0
    for r in it:
        h.update(('\x1f'.join('' if v is None else str(v) for v in r) + '\n').encode()); n += 1
    return n, h.hexdigest()


# ------------------------------------------------------------------ TUML-level statistics (pre-benchmark; no latency)
def width(v):
    return 0 if v is None else 4 if isinstance(v, int) else len(str(v).encode())


TEXT_W = {'date': 4, 'int': 4}


def stats(rows):
    """rows(t) -> iterable of the rows of table t at one scale (streamed; called once per table). Returns RC/TI and candidate-partition
    statistics in rows and logical bytes. Logical bytes follow the TUML types of their code (emp_no/dept_no/first/last/gender/title/dept_name
    TEXT = UTF-8 length; DATE 4; INT 4; salary element = 4 + 4 + 4; title element = len + 4 + 4; interval = 8). Uncompressed payload,
    no Cassandra overhead (the physical factor is applied only in the disk projection, labelled)."""
    E = {}; D = {}
    for r in rows('employees'):
        E[r[0]] = len(str(r[0])) + len(r[2].encode()) + len(r[3].encode()) + 4 + len(r[4]) + 4
    for r in rows('departments'):
        D[r[0]] = len(r[0]) + len(r[1].encode())
    nsal = Counter(); ntit = Counter(); tbytes = Counter(); tw_title = []
    for r in rows('salaries'):
        nsal[r[0]] += 1
    for r in rows('titles'):
        ntit[r[0]] += 1; tbytes[r[0]] += len(r[1].encode()) + 8; tw_title.append(len(r[1].encode()))
    emp_bytes = {e: b + 12 * nsal[e] + tbytes[e] for e, b in E.items()}
    out = {}
    for rel, tab in (('Works', 'dept_emp'), ('Manages', 'dept_manager')):
        by_d = defaultdict(set); by_e = defaultdict(set); inst = Counter(); part_rows = Counter(); part_bytes = Counter(); dpart_bytes = Counter()
        for emp, dep, f, to in rows(tab):
            by_d[dep].add(emp); by_e[emp].add(dep); inst[(emp, dep)] += 1
            part_rows[dep] += 1; part_bytes[dep] += emp_bytes[emp] + 8 + len(dep)
            dpart_bytes[emp] += D[dep] + 8 + len(str(emp))
        recs = sum(inst.values())
        out[rel] = {'RC(Departments->Employees)': sum(len(v) for v in by_d.values()) / len(D),
                    'RC(Employees->Departments)_over_participants': sum(len(v) for v in by_e.values()) / len(by_e),
                    'RC(Employees->Departments)_over_all_employees': sum(len(v) for v in by_e.values()) / len(E),
                    'TI(relationship)': recs / len(inst), 'interval_records': recs, 'participating_employees': len(by_e),
                    'max_employees_per_department': max(len(v) for v in by_d.values()), 'max_departments_per_employee': max(len(v) for v in by_e.values()),
                    'dept_partition_with_employee_copies': {'rows_max': max(part_rows.values()), 'rows_mean': recs / len(part_rows),
                                                            'logical_bytes_max': max(part_bytes.values()), 'logical_bytes_mean': sum(part_bytes.values()) / len(part_bytes),
                                                            'logical_bytes_total': sum(part_bytes.values())},
                    'employee_partition_with_department_copies': {'rows_max': max(sum(inst[(e, d)] for d in by_e[e]) for e in by_e),
                                                                  'logical_bytes_total': sum(dpart_bytes.values()), 'logical_bytes_max': max(dpart_bytes.values())},
                    'reference_set_bytes': {'on_employee_side_total': sum(len(d) + 8 for e in by_e for d in by_e[e]),
                                            'on_department_side_total': sum(len(str(e)) + 8 for d in by_d for e in by_d[d]),
                                            'on_department_side_max_partition': max(sum(len(str(e)) + 8 for e in v) for v in by_d.values())}}
    hs = [nsal[e] for e in E]; ht = [ntit[e] for e in E]
    out['Employees'] = {'n': len(E), 'TI(class)': 1.0, 'salary_history_per_employee': {'mean': sum(hs) / len(E), 'max': max(hs), 'min': min(hs)},
                        'title_history_per_employee': {'mean': sum(ht) / len(E), 'max': max(ht), 'min': min(ht)},
                        'employee_payload_logical_bytes': {'mean': sum(emp_bytes.values()) / len(E), 'max': max(emp_bytes.values())},
                        'base_table_logical_bytes_total': sum(emp_bytes.values())}
    out['Departments'] = {'n': len(D), 'row_logical_bytes_mean': sum(D.values()) / len(D), 'base_table_logical_bytes_total': sum(D.values())}
    out['text_widths_LBP1_title'] = {'mean': sum(tw_title) / len(tw_title), 'max': max(tw_title)}
    return out


def text_widths(T):
    """Average/maximum UTF-8 widths of the text attributes at SF1 (LBP-1 input)."""
    E = T['employees']; D = T['departments']
    tw = {'emp_no(text)': [len(str(r[0])) for r in E], 'first_name': [len(r[2].encode()) for r in E], 'last_name': [len(r[3].encode()) for r in E],
          'gender': [len(r[4]) for r in E], 'dept_no': [len(r[0]) for r in D], 'dept_name': [len(r[1].encode()) for r in D], 'title': [len(r[1].encode()) for r in T['titles']]}
    return {k: {'mean': sum(v) / len(v), 'max': max(v), 'min': min(v)} for k, v in tw.items()}
