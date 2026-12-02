"""Step 06 - physical tables of the measured set, their DDL and the loaders (no timing here).

Mozaffari side: the DDL of every configuration is THEIR generated.cql (Step 05, hashed in the preregistration). Physical deduplication:
a table of their generator is fully determined by its structure, so identical tables across configurations are stored once per keyspace
under a structural name (Employees -> emp_w<Works_dept_no?>m<Manages_dept_no?>, Departments -> dept_w<Works_emp_no?>m<Manages_emp_no?>,
copy tables keep their name). A configuration = the set of its physical tables. The A/A keyspaces hold a second, independent copy.
SchemaLens side: the V9 canonical specs of the frozen deployments (TABLES.json), deduplicated by physical_id (the same rule the method
uses); departments keyed by the integer surrogate of dept_no (dXXX -> XXX; vertical copy c -> c*1000 + XXX).
Loading: consistency ALL (every replica receives every row), prepared INSERTs, 4 worker processes pinned to the client CPUs.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import multiprocessing as mp
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
sys.path.insert(0, str(MT / 'step01_dataset'))
import lib01 as L  # noqa: E402

S4 = MT / 'step04_prebenchmark_v3'
S5 = MT / 'step05_mozaffari_space'
SP = json.loads((S5 / 'MZF_SPACE.json').read_text())
MS = json.loads((S5 / 'MEASURED_SET.json').read_text())
D = dt.date.fromisoformat
CLIENT_CPUS = {8, 9, 10, 11}


# ------------------------------------------------------------------ Mozaffari DDL (their generated.cql, renamed physically)
def _stmts(cql):
    return [s.strip() for s in re.split(r';\s*\n?', cql) if s.strip()]


def mz_physical_name(tname, cols):
    if tname == 'Employees':
        return f"emp_w{int('Works_dept_no' in cols)}m{int('Manages_dept_no' in cols)}"
    if tname == 'Departments':
        return f"dept_w{int('Works_emp_no' in cols)}m{int('Manages_emp_no' in cols)}"
    return tname.lower()


def mz_config_tables(cid):
    """{physical_name: CREATE TABLE statement (renamed)} and the UDT statements of configuration cid (their DDL)."""
    tables, types = {}, []
    for st in _stmts((S5 / 'configs' / cid / 'generated.cql').read_text()):
        m = re.match(r'CREATE TABLE IF NOT EXISTS (\w+) \((.*)\)$', st, re.S)
        if m:
            phys = mz_physical_name(m.group(1), m.group(2))
            tables[phys] = f'CREATE TABLE IF NOT EXISTS {phys} ({m.group(2)})'
        else:
            types.append(st)
    return tables, types


def mz_structure(stmt):
    m = re.match(r'CREATE TABLE IF NOT EXISTS (\w+) \((.*)\)$', stmt, re.S)
    body = m.group(2); pk = re.search(r'PRIMARY KEY \((.*)\)', body).group(1)
    cols = sorted(c.strip().lower() for c in re.split(r',(?![^<]*>)', re.sub(r',?\s*PRIMARY KEY \(.*\)', '', body)) if c.strip())
    return (m.group(1), tuple(cols), pk.lower())


def mz_keyspace_ddl(cids):
    tables, types = {}, {}
    for c in cids:
        t, ty = mz_config_tables(c)
        for k, v in t.items():
            if k in tables:
                assert mz_structure(tables[k]) == mz_structure(v), (k, c)
            else:
                tables[k] = v
        for s in ty:
            n = re.match(r'CREATE TYPE IF NOT EXISTS (\w+)', s).group(1).lower()
            types.setdefault(n, s)
    return types, tables


# ------------------------------------------------------------------ SchemaLens specs
def sl_deployments():
    """{deployment_id: {'tables': {cid: spec}, 'routes': {...}}} for every SchemaLens deployment of the measured set."""
    out = {}
    srcs = [S4 / 'outputs_v2' / v / 'prebenchmark' for v in ('SL_mix_W1', 'SL_mix_W2', 'SL_mix_W3', 'SL_mix_W4', 'SL_mix_W5', 'SL_unica')]
    srcs += [S4 / 'ablation_C6R_v2' / 'SL_unica' / 'prebenchmark']
    for pre in srcs:
        tabs = json.loads((pre / 'TABLES.json').read_text())
        for h in json.loads((pre / '09_hbench_v3.json').read_text()):
            if h['deployment_id'] in MS['schemalens']:
                out.setdefault(h['deployment_id'], {'tables': {c: tabs[c] for c in h['tables']}, 'routes': h['routes']})
    assert set(out) == set(MS['schemalens']), set(MS['schemalens']) - set(out)
    return out


SL_TYPES = {'id': 'int', 'department_id': 'int', 'employee_id': 'int', 'from_date': 'date', 'to_date': 'date', 'salary': 'int', 'title': 'text',
            'first_name': 'text', 'last_name': 'text', 'gender': 'text', 'birth_date': 'date', 'hire_date': 'date', 'dept_name': 'text',
            'employee_first_name': 'text', 'employee_last_name': 'text', 'department_dept_name': 'text'}


def colname(c):
    return c.replace('.', '_')


def sl_ddl(spec):
    cols = [p for p in spec['partition']] + [c for c, _ in spec['clustering']] + [colname(c) for c in spec['columns']]
    cols = list(dict.fromkeys(cols))
    pk = f"(({', '.join(spec['partition'])})" + ''.join(f', {c}' for c, _ in spec['clustering']) + ')'
    return f"CREATE TABLE IF NOT EXISTS {spec['name']} ({', '.join(f'{c} {SL_TYPES[c]}' for c in cols)}, PRIMARY KEY {pk})", cols


def dept_int(d):
    if '_v' in d:
        b, c = d.split('_v'); return int(c) * 1000 + int(b[1:])
    return int(d[1:])


# ------------------------------------------------------------------ source rows at a scale
class Source:
    def __init__(self, scale):
        m, k = ('horizontal', 1) if scale == 'SF1' else (('horizontal' if scale.endswith('_H') else 'vertical'), int(scale[2:].split('_')[0]))
        T = {t: L.parse_table(t) for t in L.COLS}
        g = lambda t: list(L.scaled(t, T[t], m, k))
        self.employees, self.departments = g('employees'), g('departments')
        self.works, self.manages, self.salaries, self.titles = g('dept_emp'), g('dept_manager'), g('salaries'), g('titles')
        self.emp = {r[0]: r for r in self.employees}; self.dname = dict(self.departments)
        self.sal, self.tit = defaultdict(set), defaultdict(set)
        for e, s, f, t in self.salaries:
            self.sal[e].add((s, D(f), D(t)))
        for e, ti, f, t in self.titles:
            self.tit[e].add((ti, D(f), D(t)))

    # Mozaffari rows (column order = the INSERT column list)
    def mz_rows(self, phys):
        if phys.startswith('emp_w'):
            w, m = phys[5] == '1', phys[7] == '1'
            wd, md = defaultdict(set), defaultdict(set)
            if w:
                for e, d, f, t in self.works:
                    wd[e].add((d, D(f), D(t)))
            if m:
                for e, d, f, t in self.manages:
                    md[e].add((d, D(f), D(t)))
            cols = ['emp_no', 'salaries', 'gender', 'titles', 'first_name', 'last_name', 'birth_date', 'employees_timepoint'] + \
                   (['works_dept_no'] if w else []) + (['manages_dept_no'] if m else [])
            def gen():
                for e, b, fn, ln, gd, h in self.employees:
                    yield (str(e), self.sal[e] or None, gd, self.tit[e] or None, fn, ln, D(b), D(h)) + ((wd[e] or None,) if w else ()) + ((md[e] or None,) if m else ())
            return cols, gen
        if phys.startswith('dept_w'):
            w, m = phys[6] == '1', phys[8] == '1'
            we, me = defaultdict(set), defaultdict(set)
            for e, d, f, t in (self.works if w else []):
                we[d].add((str(e), D(f), D(t)))
            for e, d, f, t in (self.manages if m else []):
                me[d].add((str(e), D(f), D(t)))
            cols = ['dept_no', 'dept_name'] + (['works_emp_no'] if w else []) + (['manages_emp_no'] if m else [])
            return cols, lambda: ((d, n) + ((we[d] or None,) if w else ()) + ((me[d] or None,) if m else ()) for d, n in self.departments)
        rel = 'works' if 'works' in phys else 'manages'; src = self.works if rel == 'works' else self.manages
        if phys.startswith('employees_'):
            cols = ['dept_no', 'emp_no', f'{rel}_starttime', f'{rel}_endtime', 'salaries', 'gender', 'titles', 'last_name', 'first_name', 'birth_date', 'employees_timepoint']
            def gen():
                for e, d, f, t in src:
                    _, b, fn, ln, gd, h = self.emp[e]
                    yield (d, str(e), D(f), D(t), self.sal[e] or None, gd, self.tit[e] or None, ln, fn, D(b), D(h))
            return cols, gen
        cols = ['emp_no', 'dept_no', f'{rel}_starttime', f'{rel}_endtime', 'dept_name']
        return cols, lambda: ((str(e), d, D(f), D(t), self.dname[d]) for e, d, f, t in src)

    # SchemaLens rows: one dict per entity row, then projected on the table columns
    def sl_rows(self, spec, cols):
        ent = spec['row_entity']
        def gen():
            if ent in ('works', 'manages'):
                for i, (e, d, f, t) in enumerate(self.works if ent == 'works' else self.manages):
                    _, b, fn, ln, gd, h = self.emp[e]
                    r = {'id': i, 'employee_id': e, 'department_id': dept_int(d), 'from_date': D(f), 'to_date': D(t), 'employee_first_name': fn,
                         'employee_last_name': ln, 'department_dept_name': self.dname[d]}
                    yield tuple(r[c] for c in cols)
            elif ent == 'employees':
                for e, b, fn, ln, gd, h in self.employees:
                    r = {'id': e, 'birth_date': D(b), 'first_name': fn, 'last_name': ln, 'gender': gd, 'hire_date': D(h)}
                    yield tuple(r[c] for c in cols)
            elif ent == 'departments':
                for d, n in self.departments:
                    yield tuple({'id': dept_int(d), 'dept_name': n}[c] for c in cols)
            elif ent == 'salaries':
                for i, (e, s, f, t) in enumerate(self.salaries):
                    yield tuple({'id': i, 'employee_id': e, 'salary': s, 'from_date': D(f), 'to_date': D(t)}[c] for c in cols)
            elif ent == 'titles':
                for i, (e, ti, f, t) in enumerate(self.titles):
                    yield tuple({'id': i, 'employee_id': e, 'title': ti, 'from_date': D(f), 'to_date': D(t)}[c] for c in cols)
            else:
                raise ValueError(ent)
        if spec['families'] == ['C6-R']:                         # reverse index: one entry per relationship row of the department
            src = self.works if ent == 'works' else self.manages
            return lambda: ((dept_int(d), e, i) for i, (e, d, f, t) in enumerate(src))
        return gen


# ------------------------------------------------------------------ loading
def _worker_init(ips, ks):
    os.sched_setaffinity(0, CLIENT_CPUS)
    global _S
    from cassandra.cluster import Cluster
    from cassandra import ConsistencyLevel
    c = Cluster(ips, protocol_version=5); s = c.connect(ks); s.default_timeout = 120; s.default_consistency_level = ConsistencyLevel.ALL
    _S = {'s': s, 'prep': {}}


def _worker_load(args):
    """Idempotent INSERTs: a chunk with failed rows is retried row by row (up to 5 times each); exceptions never cross the process
    boundary (a WriteTimeout does not unpickle in the parent and would hang the pool - incident B_SF1 load, 2026-12-01)."""
    import time as _t
    from cassandra.concurrent import execute_concurrent_with_args
    cql, rows = args
    p = _S['prep'].get(cql) or _S['prep'].setdefault(cql, _S['s'].prepare(cql))
    res = execute_concurrent_with_args(_S['s'], p, rows, concurrency=16, raise_on_first_error=False)
    failed = [r for r, (ok, _) in zip(rows, res) if not ok]
    for r in failed:
        for k in range(5):
            try:
                _S['s'].execute(p, r); break
            except Exception as e:
                if k == 4:
                    return ('ERROR', f'{type(e).__name__}: {str(e)[:200]}')
                _t.sleep(2 * (k + 1))
    return len(rows)


def load_table(ips, ks, table, cols, gen, chunk=2000):
    cql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    n = 0; h = hashlib.sha256()
    def chunks():
        buf = []
        for r in gen():
            buf.append(r); h.update(repr(r).encode())
            if len(buf) >= chunk:
                yield (cql, buf); buf = []
        if buf:
            yield (cql, buf)
    with mp.get_context('fork').Pool(4, initializer=_worker_init, initargs=(ips, ks)) as pool:
        for k in pool.imap_unordered(_worker_load, chunks()):
            if isinstance(k, tuple):
                raise RuntimeError(f'load {ks}.{table}: {k[1]}')
            n += k
    return n, h.hexdigest()


# ------------------------------------------------------------------ keyspace contents of the measured set
def keyspace_plan(include_c6r=True):
    sl = sl_deployments()
    h1 = sorted(set(MS['h1'].values())); c6r = [d for d in sl if d not in h1]
    sl_ids = h1 + (c6r if include_c6r else [])
    mz_ids = sorted(MS['mozaffari']); mzf_ids = sorted(set(MS['MZF'].values()))
    sl_tabs = {}
    for d in sl_ids:
        for spec in sl[d]['tables'].values():
            sl_tabs.setdefault(spec['name'], spec)
    aa_sl = {}
    for d in h1:
        for spec in sl[d]['tables'].values():
            if 'C0-archive' not in spec['families']:
                aa_sl.setdefault(spec['name'], spec)
    return {'sl': sl_tabs, 'sl_aa': aa_sl, 'mz': mz_ids, 'mz_aa': mzf_ids, 'sl_deployments': sl, 'h1': h1, 'c6r': c6r}
