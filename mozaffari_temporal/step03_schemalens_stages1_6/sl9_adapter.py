"""Step 03 adapter: runs the SchemaLens Stages 1-6 implementation of the RUBiS V9 pipeline (rubis/v9_original/schemalens_v9,
UNMODIFIED, imported read-only) on the Employees TUML of Mozaffari et al.

How "without adjustments" is achieved: the V9 stage modules read their inputs through module-level globals and stage files under RUN.
This adapter builds an isolated package `sl9_mzf` whose __path__ is the original V9 source directory, and registers three replacement
modules BEFORE any stage module is imported:
  sl9_mzf.common   = the original common.py executed unchanged, then RUN/STAGES_DIR/STATE/LOG redirected to step03_.../v9run
  sl9_mzf.contract = the Employees semantic contract (CONTRACT, READ_IDS, WRITE_IDS) in the V9 contract format
  sl9_mzf.phase1b  = CATALOG (the original catalog.yaml, C0-C8 and parameters) and SIZES (verified equal to phase1b.py by AST)
schema_map, stages, phase2, routes and phase2_stages are then executed from the original files. Their RUBiS-specific module constant
WORKLOADS (the four RUBiS mixes) is set to ('W1', ..., 'W5') after import; it is the scenario input, not method logic.
Inputs written under v9run/stages (V9 formats): E02 SOURCE_COUNTS, E03 CONCEPTUAL_SCHEMA, E04 STATS, E05 WORKLOAD.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
V9SRC = REPO / 'rubis/v9_original/schemalens_v9'
RUN = HERE / 'v9run'
PKG = 'sl9_mzf'
MIXES = ('W1', 'W2', 'W3', 'W4', 'W5')
OPS = {1: 'Q1', 2: 'Q2', 3: 'Q3', 4: 'Q4', 5: 'U1', 6: 'U2'}


# ------------------------------------------------------------------ Employees contract (V9 format)
def _r(entity, where, project, **kw):
    return {"kind": "read", "entity": entity, "where": where, "project": project, "order": kw.get("order", []),
            "limit": kw.get("limit"), "distinct": kw.get("distinct"), "require": kw.get("require", []),
            "fallback": kw.get("fallback", {}), "ctx_out": kw.get("ctx_out", {}), "deviation": kw.get("deviation")}


CONTRACT = {
    1: _r("works", [("department_id", "=", "param:dept_no")],
          [("employees.first_name", "employee.first_name"), ("employees.last_name", "employee.last_name"),
           ("works.from_date", "from_date"), ("works.to_date", "to_date")],
          deviation="multiset of every Works interval of the department (no order, no limit; appendix Q1)"),
    2: _r("manages", [("department_id", "=", "param:dept_no")],
          [("employees.first_name", "employee.first_name"), ("employees.last_name", "employee.last_name"),
           ("manages.from_date", "from_date"), ("manages.to_date", "to_date")], deviation="multiset (appendix Q2)"),
    3: _r("manages", [("employee_id", "=", "param:emp_no")],
          [("departments.dept_name", "department.dept_name"), ("manages.from_date", "from_date"), ("manages.to_date", "to_date")],
          deviation="multiset (appendix Q3)"),
    4: _r("works", [("employee_id", "=", "param:emp_no")],
          [("departments.dept_name", "department.dept_name"), ("works.from_date", "from_date"), ("works.to_date", "to_date")],
          deviation="multiset (appendix Q4)"),
    5: {"kind": "write", "op": "INSERT", "entity": "salaries",
        "values": {"id": "param:new_id", "salary": "param:salary", "from_date": "param:from_date", "to_date": "param:to_date",
                   "employee_id": "param:emp_no"},
        "event": {"write_event": "const:U1_NewSalary", "employee_id": "param:emp_no"},
        "deviation": "U1 of the TUML (new temporal instance of Employees.Salaries) expressed as an INSERT of the temporal-attribute entity"},
    6: {"kind": "write", "op": "UPDATE", "entity": "departments", "key": "param:dept_no", "values": {"dept_name": "param:dept_name"},
        "event": {"write_event": "const:U2_RenameDepartment", "department_id": "param:dept_no"}},
}
WRITE_IDS = sorted(s for s, c in CONTRACT.items() if c["kind"] == "write")
READ_IDS = sorted(s for s, c in CONTRACT.items() if c["kind"] == "read")


# ------------------------------------------------------------------ V9-format inputs from Steps 01/02
def build_inputs():
    st = json.loads((MT / 'step01_dataset/STAGE2_STATISTICS.json').read_text())['SF1']
    tw = st['text_widths_LBP1']
    mixes = json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes']
    sz = lambda k: round(tw[k]['mean'])
    A = lambda n, t, s=None: {"name": n, "type": t, "size": s, "distinct_count_optimizer": None}
    ents = {
        "departments": {"attributes": [A("id", "ID"), A("dept_name", "String", sz('dept_name'))], "key": ["id"],
                        "source_columns": {"id": "dept_no", "dept_name": "dept_name"}, "source_table": "test_db.departments"},
        "employees": {"attributes": [A("id", "ID"), A("first_name", "String", sz('first_name')), A("last_name", "String", sz('last_name')),
                                     A("birth_date", "Date"), A("gender", "String", sz('gender')), A("hire_date", "Date")], "key": ["id"],
                      "source_columns": {"id": "emp_no", "first_name": "first_name", "last_name": "last_name", "birth_date": "birth_date",
                                         "gender": "gender", "hire_date": "hire_date"}, "source_table": "test_db.employees"},
        "salaries": {"attributes": [A("id", "ID"), A("salary", "Integer"), A("from_date", "Date"), A("to_date", "Date")], "key": ["id"],
                     "source_columns": {"id": "row_number", "salary": "salary", "from_date": "from_date", "to_date": "to_date", "employee_id": "emp_no"},
                     "source_table": "test_db.salaries"},
        "titles": {"attributes": [A("id", "ID"), A("title", "String", round(st['text_widths_LBP1']['title']['mean'])), A("from_date", "Date"), A("to_date", "Date")],
                   "key": ["id"], "source_columns": {"id": "row_number", "title": "title", "from_date": "from_date", "to_date": "to_date", "employee_id": "emp_no"},
                   "source_table": "test_db.titles"},
        "works": {"attributes": [A("id", "ID"), A("from_date", "Date"), A("to_date", "Date")], "key": ["id"],
                  "source_columns": {"id": "row_number", "from_date": "from_date", "to_date": "to_date", "employee_id": "emp_no", "department_id": "dept_no"},
                  "source_table": "test_db.dept_emp"},
        "manages": {"attributes": [A("id", "ID"), A("from_date", "Date"), A("to_date", "Date")], "key": ["id"],
                    "source_columns": {"id": "row_number", "from_date": "from_date", "to_date": "to_date", "employee_id": "emp_no", "department_id": "dept_no"},
                    "source_table": "test_db.dept_manager"}}
    R = lambda frm, name, to, fk, inv: {"from": frm, "name": name, "to": to, "fk_attribute": fk, "inverse": inv, "cardinality": "N:1"}
    rels = [R("salaries", "employee", "employees", "employee_id", "salaries"), R("titles", "employee", "employees", "employee_id", "titles"),
            R("works", "employee", "employees", "employee_id", "works"), R("works", "department", "departments", "department_id", "works"),
            R("manages", "employee", "employees", "employee_id", "manages"), R("manages", "department", "departments", "department_id", "manages")]
    schema = {"entities": ents, "relationships": rels, "source_model": "step02_workload_oracle/nose/employees_model.rb",
              "note": "temporal attributes/relationships of the TUML as NoSE entities with [from_date, to_date); ids of the temporal entities are row numbers; "
                      "dept_no is encoded as an integer surrogate on the SchemaLens side (dXXX -> XXX, vertical dXXX_vC -> C*1000+XXX; DECISION_LOG D-MZF-002)"}
    counts = {"departments": st['Departments']['n'], "employees": st['Employees']['n'], "salaries": 2844047, "titles": 443308,
              "works": st['Works']['interval_records'], "manages": st['Manages']['interval_records']}
    n_emp, n_dep = counts['employees'], counts['departments']
    fan = lambda per_target, parents: {"mean": per_target, "parents": parents}
    stats = {"relationships": {
        "works.department -> departments (inverso: departments.works)": {"fk": "works.department_id", "fanout_per_target": fan(counts['works'] / n_dep, n_dep)},
        "works.employee -> employees (inverso: employees.works)": {"fk": "works.employee_id", "fanout_per_target": fan(counts['works'] / n_emp, n_emp)},
        "manages.department -> departments (inverso: departments.manages)": {"fk": "manages.department_id", "fanout_per_target": fan(counts['manages'] / n_dep, n_dep)},
        "manages.employee -> employees (inverso: employees.manages)": {"fk": "manages.employee_id", "fanout_per_target": fan(counts['manages'] / n_emp, n_emp)},
        "salaries.employee -> employees (inverso: employees.salaries)": {"fk": "salaries.employee_id", "fanout_per_target": fan(counts['salaries'] / n_emp, n_emp)},
        "titles.employee -> employees (inverso: employees.titles)": {"fk": "titles.employee_id", "fanout_per_target": fan(counts['titles'] / n_emp, n_emp)}},
        "range_selectivity": {"items.end_date >= 2010-01-01 (since fixo da carga)": 1.0},
        "composite_partitions": {}, "entity_counts": counts,
        "note": "fan-out means over ALL target instances (V9 E4 convention); the range-selectivity key is the literal key the V9 code looks up; "
                "Employees has no range predicate, so its value 1.0 is never used (DECLARED)"}
    wl = {"statement_frequency_per_request": {w: {str(s): mixes[w]['f_m_normalised'][OPS[s]] for s in OPS} for w in MIXES},
          "statements": {str(s): OPS[s] for s in OPS}, "source": "step02_workload_oracle/MIXES.json"}
    for d, name, obj in (("E02_source_data", "SOURCE_COUNTS.json", {"base_counts": counts}), ("E03_conceptual_schema", "CONCEPTUAL_SCHEMA.json", schema),
                         ("E04_observed_stats", "STATS.json", stats), ("E05_workload", "WORKLOAD.json", wl)):
        p = RUN / 'stages' / d; p.mkdir(parents=True, exist_ok=True)
        (p / name).write_text(json.dumps(obj, indent=1, sort_keys=True) + '\n')


# ------------------------------------------------------------------ isolated V9 package
def load_v9():
    if PKG in sys.modules:
        return sys.modules[f'{PKG}.phase2'], sys.modules[f'{PKG}.routes'], sys.modules[f'{PKG}.phase2_stages']
    pkg = types.ModuleType(PKG); pkg.__path__ = [str(V9SRC)]; sys.modules[PKG] = pkg

    def load(name):
        spec = importlib.util.spec_from_file_location(f'{PKG}.{name}', V9SRC / f'{name}.py')
        m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; spec.loader.exec_module(m); return m
    common = load('common')
    common.RUN = RUN; common.STAGES_DIR = RUN / 'stages'; common.STATE = RUN / 'STATE.json'; common.LOG = RUN / 'run.log'
    con = types.ModuleType(f'{PKG}.contract'); con.CONTRACT, con.READ_IDS, con.WRITE_IDS = CONTRACT, READ_IDS, WRITE_IDS
    sys.modules[con.__name__] = con
    tree = ast.parse((V9SRC / 'phase1b.py').read_text())
    sizes = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'SIZES')
    p1b = types.ModuleType(f'{PKG}.phase1b'); p1b.CATALOG = V9SRC / 'catalog.yaml'; p1b.SIZES = sizes
    sys.modules[p1b.__name__] = p1b
    for name in ('schema_map', 'stages', 'phase2', 'routes', 'phase2_stages'):
        load(name)
    sys.modules[f'{PKG}.phase2'].WORKLOADS = MIXES
    return sys.modules[f'{PKG}.phase2'], sys.modules[f'{PKG}.routes'], sys.modules[f'{PKG}.phase2_stages']


def v9_source_hashes():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(V9SRC.glob('*.py')) + [V9SRC / 'catalog.yaml']}
