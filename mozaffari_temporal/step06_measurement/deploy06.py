"""Step 06 - one symmetric client for every deployment: prepared statements, fetch_size 5000, every page iterated, application joins
serial (as in Mozaffari's code), every update propagated to every stored copy. Each operation returns (answer, n_statements, ctx);
`undo` restores the state exactly (untimed). Answers are canonical sorted tuples comparable with the Step 02 oracle.

Mozaffari plans (configuration decisions d[Q] in {Den, Ref}):
  Q1 Den: employees_works_departments[dept]                      Ref: dept.works_emp_no -> emp[e] per element
  Q2 Den: employees_manages_departments[dept]                    Ref: dept.manages_emp_no -> emp[e]
  Q3 Den: departments_manages_employees[emp]                     Ref: emp.manages_dept_no -> dept[d]
  Q4 Den: departments_works_employees[emp]                       Ref: emp.works_dept_no  -> dept[d]
  U1: emp.salaries += {s}; + every employees_*_departments row of the employee (departments found through emp.*_dept_no or the
      departments_*_employees partition, whichever the configuration stores) -- as their W3 code does
  U2: dept.dept_name = n; + every departments_*_employees row of the department (employees found through employees_*_departments or
      dept.*_emp_no) -- as their W2 code does for the manages copy
SchemaLens plans: the frozen routes (C001.. names) of the deployment; C6-R reverse index maintains the full dept_name copies on U2.
"""
from __future__ import annotations

import datetime as dt
import time
import uuid

from data06 import colname, dept_int

D = dt.date.fromisoformat
TIMEOUT_S = 900.0


class Censored(Exception):
    pass


def _deadline(t0):
    if time.perf_counter() - t0 > TIMEOUT_S:
        raise Censored()


class Base:
    def __init__(self, s, ks, name):
        self.s, self.ks, self.name = s, ks, name; self._p = {}

    def p(self, cql):
        if cql not in self._p:
            self._p[cql] = self.s.prepare(cql.replace('{ks}', self.ks))
        return self._p[cql]

    first_page = False

    def x(self, cql, args):
        if self.first_page and cql.lstrip().upper().startswith('SELECT'):   # AS_PUBLISHED_FIRST_PAGE sensitivity: reads only (simple statement, first page)
            from cassandra.query import SimpleStatement
            rs = self.s.execute(SimpleStatement(cql.replace('{ks}', self.ks).replace('?', '%s'), fetch_size=5000), args)
            return list(rs.current_rows)
        return list(self.s.execute(self.p(cql), args))


class Mozaffari(Base):
    def __init__(self, s, ks, cid, space):
        super().__init__(s, ks, f'MZF_{cid}'); self.cid = cid
        self.d = space['configurations'][cid]['decisions']
        R = lambda q: self.d[q] == 'Ref'
        self.emp = f"{{ks}}.emp_w{int(R('Q4'))}m{int(R('Q3'))}"; self.dept = f"{{ks}}.dept_w{int(R('Q1'))}m{int(R('Q2'))}"
        self.tables = [self.emp.split('.')[1], self.dept.split('.')[1]] + [t for q, t in (('Q1', 'employees_works_departments'), ('Q2', 'employees_manages_departments'),
                                                                                         ('Q3', 'departments_manages_employees'), ('Q4', 'departments_works_employees')) if not R(q)]
        self.ops = ['Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2']; self.not_maintainable = []

    # ---------------------------------------------------------- reads
    def read(self, op, x, t0):
        rel = 'works' if op in ('Q1', 'Q4') else 'manages'
        if op in ('Q1', 'Q2'):
            if self.d[op] == 'Den':
                rows = self.x(f'SELECT first_name, last_name, {rel}_starttime, {rel}_endtime FROM {{ks}}.employees_{rel}_departments WHERE dept_no=?', (x['dept_no'],))
                return tuple(sorted((r[0], r[1], str(r[2]), str(r[3])) for r in rows)), 1
            refs = self.x(f'SELECT {rel}_emp_no FROM {self.dept} WHERE dept_no=?', (x['dept_no'],))
            out, n = [], 1
            for e, f, t in (refs[0][0] or ()) if refs else ():
                _deadline(t0)
                r = self.x(f'SELECT first_name, last_name FROM {self.emp} WHERE emp_no=?', (e,)); n += 1
                out.append((r[0][0], r[0][1], str(f), str(t)))
            return tuple(sorted(out)), n
        if self.d[op] == 'Den':
            rows = self.x(f'SELECT dept_name, {rel}_starttime, {rel}_endtime FROM {{ks}}.departments_{rel}_employees WHERE emp_no=?', (str(x['emp_no']),))
            return tuple(sorted((r[0], str(r[1]), str(r[2])) for r in rows)), 1
        refs = self.x(f'SELECT {rel}_dept_no FROM {self.emp} WHERE emp_no=?', (str(x['emp_no']),))
        out, n = [], 1
        for d, f, t in (refs[0][0] or ()) if refs else ():
            _deadline(t0)
            r = self.x(f'SELECT dept_name FROM {self.dept} WHERE dept_no=?', (d,)); n += 1
            out.append((r[0][0], str(f), str(t)))
        return tuple(sorted(out)), n

    # ---------------------------------------------------------- writes
    def _emp_depts(self, rel, e):
        if self.d['Q4' if rel == 'works' else 'Q3'] == 'Ref':
            r = self.x(f'SELECT {rel}_dept_no FROM {self.emp} WHERE emp_no=?', (e,))
            return sorted({v[0] for v in (r[0][0] or ())}) if r else []
        return sorted({r[0] for r in self.x(f'SELECT dept_no FROM {{ks}}.departments_{rel}_employees WHERE emp_no=?', (e,))})

    def _dept_emps(self, rel, d):
        if self.d['Q1' if rel == 'works' else 'Q2'] == 'Ref':
            r = self.x(f'SELECT {rel}_emp_no FROM {self.dept} WHERE dept_no=?', (d,))
            return sorted({v[0] for v in (r[0][0] or ())}) if r else []
        return sorted({r[0] for r in self.x(f'SELECT emp_no FROM {{ks}}.employees_{rel}_departments WHERE dept_no=?', (d,))})

    def _u1(self, e, elem, sign, t0):
        n = 1
        self.x(f'UPDATE {self.emp} SET salaries = salaries {sign} ? WHERE emp_no=?', ({elem}, e))
        for rel, q in (('works', 'Q1'), ('manages', 'Q2')):
            if self.d[q] == 'Den':
                for dno in self._emp_depts(rel, e):
                    _deadline(t0)
                    self.x(f'UPDATE {{ks}}.employees_{rel}_departments SET salaries = salaries {sign} ? WHERE dept_no=? AND emp_no=?', ({elem}, dno, e)); n += 2
        return n

    def _u2(self, dno, name, t0):
        n = 1
        self.x(f'UPDATE {self.dept} SET dept_name=? WHERE dept_no=?', (name, dno))
        for rel, q in (('manages', 'Q3'), ('works', 'Q4')):
            if self.d[q] == 'Den':
                emps = self._dept_emps(rel, dno); n += 1
                for e in emps:
                    _deadline(t0)
                    self.x(f'UPDATE {{ks}}.departments_{rel}_employees SET dept_name=? WHERE emp_no=? AND dept_no=?', (name, e, dno)); n += 1
        return n

    def write(self, op, x, t0, ctx):
        if op == 'U1':
            elem = (x['salary'], D(x['from_date']), D(x['to_date']))
            return self._u1(str(x['emp_no']), elem, '+', t0)
        return self._u2(x['dept_no'], x['dept_name'], t0)

    def undo(self, op, x, ctx):
        if op == 'U1':
            if not ctx['pre_existing']:
                self._u1(str(x['emp_no']), (x['salary'], D(x['from_date']), D(x['to_date'])), '-', time.perf_counter())
        else:
            self._u2(x['dept_no'], ctx['old_name'], time.perf_counter())

    # ---------------------------------------------------------- state verification (untimed)
    def state_errors(self, oracle_names, u1_items):
        err = 0
        for dno, nm in oracle_names.items():
            r = self.x(f'SELECT dept_name FROM {self.dept} WHERE dept_no=?', (dno,)); err += r[0][0] != nm
            for rel, q in (('manages', 'Q3'), ('works', 'Q4')):
                if self.d[q] == 'Den':
                    for e in self._dept_emps(rel, dno)[:200]:
                        r = self.x(f'SELECT dept_name FROM {{ks}}.departments_{rel}_employees WHERE emp_no=? AND dept_no=?', (e, dno)); err += r[0][0] != nm
        for e, elem, expected_present in u1_items:
            r = self.x(f'SELECT salaries FROM {self.emp} WHERE emp_no=?', (str(e),))
            got = {(v[0], str(v[1]), str(v[2])) for v in (r[0][0] or ())}
            err += (((elem[0], str(elem[1]), str(elem[2])) in got) != expected_present)
        return err


class SchemaLens(Base):
    def __init__(self, s, ks, did, dep, mixes_ops):
        super().__init__(s, ks, did); self.dep = dep
        self.t = {c: spec for c, spec in dep['tables'].items()}
        self.byname = {spec['name']: spec for spec in self.t.values()}
        self.routes = {q: r.split(':')[1].split('+') for q, r in dep['routes'].items()}
        self.tables = sorted(self.byname)
        ents = {spec['row_entity']: spec for spec in self.t.values() if spec['families'] in (['C0'], ['C0', 'C6'])}
        self.departments = ents['departments']['name']; self.salaries = ents['salaries']['name']
        self.full_copies = [spec for spec in self.t.values() if 'department.dept_name' in spec['columns']]
        self.rindex = {spec['row_entity']: spec['name'] for spec in self.t.values() if spec['families'] == ['C6-R']}
        self.not_maintainable = ['U2'] if any(c['row_entity'] not in self.rindex for c in self.full_copies) else []
        self.ops = [q for q in ('Q1', 'Q2', 'Q3', 'Q4') if q in self.routes] + [u for u in ('U1', 'U2') if u not in self.not_maintainable]

    def read(self, op, x, t0):
        r = [self.t[c] for c in self.routes[op]]; main = r[0]
        if op in ('Q1', 'Q2'):
            rows = self.x(f"SELECT employee_first_name, employee_last_name, from_date, to_date FROM {{ks}}.{main['name']} WHERE department_id=?", (dept_int(x['dept_no']),))
            return tuple(sorted((a, b, str(f), str(t)) for a, b, f, t in rows)), 1
        if len(r) == 1:                                       # full copy with dept_name
            rows = self.x(f"SELECT department_dept_name, from_date, to_date FROM {{ks}}.{main['name']} WHERE employee_id=?", (x['emp_no'],))
            return tuple(sorted((a, str(f), str(t)) for a, f, t in rows)), 1
        rows = self.x(f"SELECT department_id, from_date, to_date FROM {{ks}}.{main['name']} WHERE employee_id=?", (x['emp_no'],))
        out, n = [], 1
        for d, f, t in rows:
            _deadline(t0)
            nm = self.x(f"SELECT dept_name FROM {{ks}}.{r[1]['name']} WHERE id=?", (d,)); n += 1
            out.append((nm[0][0], str(f), str(t)))
        return tuple(sorted(out)), n

    def write(self, op, x, t0, ctx):
        if op == 'U1':
            ctx['sid'] = 2_000_000_000 + (uuid.uuid4().int % 100_000_000)
            self.x(f'INSERT INTO {{ks}}.{self.salaries} (id, employee_id, salary, from_date, to_date) VALUES (?,?,?,?,?)',
                   (ctx['sid'], x['emp_no'], x['salary'], D(x['from_date']), D(x['to_date'])))
            return 1
        return self._u2(dept_int(x['dept_no']), x['dept_name'], t0)

    def _u2(self, did, name, t0):
        self.x(f'UPDATE {{ks}}.{self.departments} SET dept_name=? WHERE id=?', (name, did)); n = 1
        for c in self.full_copies:
            ix = self.rindex[c['row_entity']]
            rows = self.x(f'SELECT employee_id, id FROM {{ks}}.{ix} WHERE department_id=?', (did,)); n += 1
            for e, i in rows:
                _deadline(t0)
                self.x(f"UPDATE {{ks}}.{c['name']} SET department_dept_name=? WHERE employee_id=? AND id=?", (name, e, i)); n += 1
        return n

    def undo(self, op, x, ctx):
        if op == 'U1':
            self.x(f'DELETE FROM {{ks}}.{self.salaries} WHERE id=?', (ctx['sid'],))
        else:
            self._u2(dept_int(x['dept_no']), ctx['old_name'], time.perf_counter())

    def state_errors(self, oracle_names, u1_items):
        err = 0
        for dno, nm in oracle_names.items():
            r = self.x(f'SELECT dept_name FROM {{ks}}.{self.departments} WHERE id=?', (dept_int(dno),)); err += r[0][0] != nm
            for c in self.full_copies if 'U2' in self.ops else []:
                rows = self.x(f"SELECT employee_id, id FROM {{ks}}.{self.rindex[c['row_entity']]} WHERE department_id=?", (dept_int(dno),))
                for e, i in rows[:200]:
                    v = self.x(f"SELECT department_dept_name FROM {{ks}}.{c['name']} WHERE employee_id=? AND id=?", (e, i)); err += v[0][0] != nm
        return err


def execute(dep, op, x, ctx=None):
    """Timed execution of one operation. Returns dict(ns, answer, n_statements, censored, error)."""
    ctx = {} if ctx is None else ctx
    t0 = time.perf_counter(); t0n = time.perf_counter_ns()
    try:
        if op.startswith('Q'):
            ans, n = dep.read(op, x, t0)
        else:
            ans, n = None, dep.write(op, x, t0, ctx)
        return {'ns': time.perf_counter_ns() - t0n, 'answer': ans, 'n_statements': n, 'censored': False, 'error': None}
    except Censored:
        return {'ns': time.perf_counter_ns() - t0n, 'answer': None, 'n_statements': None, 'censored': True, 'error': 'TIMEOUT_900S'}
    except Exception as e:                                       # recorded, never silently dropped
        return {'ns': time.perf_counter_ns() - t0n, 'answer': None, 'n_statements': None, 'censored': False, 'error': f'{type(e).__name__}: {str(e)[:300]}'}


def build(session_by_ks, ksmap, did, space, sl_deps):
    """did: 'MZF_<cid>' | 'MZF_<cid>_AA' | '<sl id>' | '<sl id>_AA'."""
    aa = did.endswith('_AA'); base = did[:-3] if aa else did
    if base.startswith('MZF_'):
        ks = ksmap['mz_aa' if aa else 'mz']; d = Mozaffari(session_by_ks, ks, base[4:], space)
    else:
        ks = ksmap['sl_aa' if aa else 'sl']; d = SchemaLens(session_by_ks, ks, base, sl_deps[base], None)
    d.name = did
    return d
