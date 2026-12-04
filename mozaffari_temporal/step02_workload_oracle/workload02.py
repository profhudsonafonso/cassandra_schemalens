"""Step 02 - formal workload, mixes W1-W5, deterministic sequences and fixed instance pools (offline; no latency).

    python workload02.py   -> WORKLOAD.json, MIXES.json, SEQUENCES.json, INSTANCE_POOLS.json, nose/employees_model.rb
Semantics (MZF_CONTRACT.json + GATE00 decisions):
  Q1(dept) / Q2(dept): employees of a department over Works / Manages -> multiset of (first_name, last_name, from_date, to_date), all intervals
  Q3(emp)  / Q4(emp) : departments of an employee over Manages / Works -> multiset of (dept_name, from_date, to_date), all intervals
  U1(emp, salary, from, to): add the temporal instance (salary, from, to) to the employee's Salaries (set semantics, as set<frozen<UDT>>)
  U2(dept, name): set dept_name
Mix weights = their cost-model input files with the notebook key semantics (G3); W5 = key-case-fixed copy (G9).
Parameter domains (code evidence, MZF_CONTRACT operations.*.parameter): Q1/Q2/U2 uniform over departments; Q3 uniform over managers
(sample-data/emp_no_manager.txt = every dept_manager.emp_no); Q4 and U1 uniform over ALL employees (G4).
U1 values: salary uniform in [1000, 100000] and the constant interval 1999-06-01 -> 2000-05-31 used by their code.
Randomness: one declared seed (G8). Sequence r of mix Wi at scale s uses random.Random(f'{seed}|{s}|{Wi}|{r}'); the same sequences are used
for every configuration (paired). 10 runs per (scale, mix) as in the paper.
"""
from __future__ import annotations

import gzip
import csv
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
sys.path.insert(0, str(MT / 'step01_dataset'))
import lib01 as L  # noqa: E402

SEED = json.loads((MT / 'step00_contract/GATE00_DECISIONS.json').read_text())['G8']['seed']
OPS = ['Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2']
KEYMAP = {'q_works_departments': 'Q1', 'q_manages_departments': 'Q2', 'q_manages_employees': 'Q3', 'q_works_employees': 'Q4',
          'u_employees': 'U1', 'u_departments': 'U2'}
U1_FROM, U1_TO = '1999-06-01', '2000-05-31'
RUNS = 10
POOL = {'Q1': 'all departments', 'Q2': 'all departments', 'Q3': 30, 'Q4': 30, 'U1': 30, 'U2': 'all departments'}
SCALES = ['SF1', 'SF2_H', 'SF4_H', 'SF6_H', 'SF8_H', 'SF10_H', 'SF10_V']


def mixes():
    inp = MT / 'source/mzf_code/mapping-strategy/inputs/employee_inputs'
    files = {w: inp / f'operations_frequency_{w}.json' for w in ('W1', 'W2', 'W3', 'W4')}
    files['W5'] = MT / 'step00_contract/extracted/operations_frequency_W5_KEYCASE_NORMALISED_DIAGNOSTIC.json'
    out = {}
    for w, p in files.items():
        f = {KEYMAP[k.lower()]: float(v) for k, v in json.loads(p.read_text()).items()}
        counts = {o: round(f[o] * 100) for o in OPS}
        assert sum(counts.values()) == 100, (w, counts)
        out[w] = {'source': str(p.relative_to(MT)), 'source_sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'frequency': f,
                  'f_m_normalised': {o: f[o] / sum(f.values()) for o in OPS}, 'count_per_100': counts,
                  'read_update_split': f"{sum(counts[o] for o in OPS[:4])}/{sum(counts[o] for o in OPS[4:])}"}
    return out


def domains(scale):
    """Parameter domains at a scale, from the scaled dataset (step01 generator)."""
    mode, k = ('horizontal', 1) if scale == 'SF1' else (('horizontal' if scale.endswith('_H') else 'vertical'), int(scale[2:].split('_')[0]))
    T = {t: L.parse_table(t) for t in ('departments', 'dept_manager', 'employees')}
    depts = sorted({r[0] for r in L.scaled('departments', T['departments'], mode, k)})
    managers = sorted({r[0] for r in L.scaled('dept_manager', T['dept_manager'], mode, k)})
    emps = sorted({r[0] for r in L.scaled('employees', T['employees'], mode, k)})
    return depts, managers, emps


def params(rng, op, depts, managers, emps, step):
    if op in ('Q1', 'Q2'):
        return {'dept_no': rng.choice(depts)}
    if op == 'Q3':
        return {'emp_no': rng.choice(managers)}
    if op == 'Q4':
        return {'emp_no': rng.choice(emps)}
    if op == 'U1':
        return {'emp_no': rng.choice(emps), 'salary': rng.randint(1000, 100000), 'from_date': U1_FROM, 'to_date': U1_TO}
    return {'dept_no': rng.choice(depts), 'dept_name': ''.join(rng.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=10))}


def main():
    st = json.loads((MT / 'step01_dataset/STAGE2_STATISTICS.json').read_text())
    M = mixes()
    workload = {'operations': {
        'Q1': {'kind': 'read', 'path': 'employees.works.department', 'anchor': 'department.dept_no', 'returns': ['employees.first_name', 'employees.last_name', 'works.from_date', 'works.to_date'], 'answer': 'multiset'},
        'Q2': {'kind': 'read', 'path': 'employees.manages.department', 'anchor': 'department.dept_no', 'returns': ['employees.first_name', 'employees.last_name', 'manages.from_date', 'manages.to_date'], 'answer': 'multiset'},
        'Q3': {'kind': 'read', 'path': 'departments.manages.employee', 'anchor': 'employee.emp_no', 'returns': ['departments.dept_name', 'manages.from_date', 'manages.to_date'], 'answer': 'multiset'},
        'Q4': {'kind': 'read', 'path': 'departments.works.employee', 'anchor': 'employee.emp_no', 'returns': ['departments.dept_name', 'works.from_date', 'works.to_date'], 'answer': 'multiset'},
        'U1': {'kind': 'update', 'class': 'Employees', 'path': 'salaries.employee', 'effect': 'add (salary, from_date, to_date) to Employees.salaries (set semantics)',
               'propagation': 'every stored copy of the employee payload must receive the new instance'},
        'U2': {'kind': 'update', 'class': 'Departments', 'path': 'departments', 'effect': 'set dept_name', 'propagation': 'every stored copy of dept_name'}},
        'nose_files': ['nose/employees_model.rb', 'nose/employees_workload.rb'], 'interval_convention': 'half-open [from_date, to_date); sentinel 9999-01-01 = current',
        'evidence': 'step00_contract/MZF_CONTRACT.json operations.*; appendix-query-scenarios.pdf §A'}
    seqs, pools = {}, {}
    for s in SCALES:
        depts, managers, emps = domains(s)
        seqs[s] = {}
        for w, m in M.items():
            runs = []
            for r in range(RUNS):
                rng = random.Random(f'{SEED}|{s}|{w}|{r}')
                ops = [o for o in OPS for _ in range(m['count_per_100'][o])]; rng.shuffle(ops)
                runs.append([{'op': o, **params(rng, o, depts, managers, emps, i)} for i, o in enumerate(ops)])
            seqs[s][w] = runs
        rng = random.Random(f'{SEED}|{s}|pools')
        pools[s] = {'Q1': [{'dept_no': d} for d in depts], 'Q2': [{'dept_no': d} for d in depts], 'U2': [{'dept_no': d, 'dept_name': f'POOL{i:03d}'} for i, d in enumerate(depts)],
                    'Q3': [{'emp_no': e} for e in rng.sample(managers, min(POOL['Q3'], len(managers)))],
                    'Q4': [{'emp_no': e} for e in rng.sample(emps, POOL['Q4'])],
                    'U1': [{'emp_no': e, 'salary': rng.randint(1000, 100000), 'from_date': U1_FROM, 'to_date': U1_TO} for e in rng.sample(emps, POOL['U1'])]}
        print(s, len(depts), 'departments', len(managers), 'managers', len(emps), 'employees', flush=True)
    (HERE / 'WORKLOAD.json').write_text(json.dumps(workload, indent=1) + '\n')
    (HERE / 'MIXES.json').write_text(json.dumps({'seed': SEED, 'runs_per_mix': RUNS, 'mixes': M}, indent=1) + '\n')
    (HERE / 'SEQUENCES.json').write_text(json.dumps({'seed': SEED, 'rule': "random.Random(f'{seed}|{scale}|{mix}|{run}')", 'sequences': seqs}) + '\n')
    (HERE / 'INSTANCE_POOLS.json').write_text(json.dumps({'seed': SEED, 'rule': "random.Random(f'{seed}|{scale}|pools')", 'pool_sizes': POOL, 'pools': pools}, indent=1) + '\n')
    # NoSE model file rendered from measured SF1 statistics (no hand-written sizes)
    tw = st['SF1']['text_widths_LBP1']; n = {'departments': 9, 'employees': 300024}
    rb = (HERE / 'nose/employees_model.rb').read_text()
    for name, key in (("'dept_name', 12", 'dept_name'), ("'first_name', 6", 'first_name'), ("'last_name', 7", 'last_name'), ("'title', 15", 'title')):
        rb = rb.replace(name, f"'{key}', {round(tw[key]['mean'])}")
    (HERE / 'nose/employees_model.rb').write_text(rb.replace('# Sizes are SF1 averages', '# Sizes (rendered by workload02.py) are SF1 averages'))
    print('WORKLOAD written; mixes', {w: m['read_update_split'] for w, m in M.items()})


if __name__ == '__main__':
    main()
