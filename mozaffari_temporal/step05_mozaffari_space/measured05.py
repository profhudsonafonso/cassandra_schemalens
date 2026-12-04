"""Step 05 - structural equivalence (canonical layout lambda), measured set and the final PREREGISTRATION_MZF.json (exclusive write).

    python measured05.py equivalence      -> EQUIVALENCE.csv, LAMBDA.json, MEASURED_SET.json
    python measured05.py prereg           -> ../step05_mozaffari_space/PREREGISTRATION_MZF.json (mode 'x', once)
Canonical layout lambda of a table = (row semantics, partition anchor, clustering, frozenset of semantic columns), with columns mapped to TUML
attributes (Mozaffari names and SchemaLens names -> employee.first_name, works.interval, employee.salaries[] ...). A deployment's lambda is the
set of its table lambdas; two deployments are structurally equal iff the sets are equal. Routes per query are compared as access patterns.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
S4 = MT / 'step04_prebenchmark_v3'
SP = json.loads((HERE / 'MZF_SPACE.json').read_text())
VARIANTS = ['SL_mix_W1', 'SL_mix_W2', 'SL_mix_W3', 'SL_mix_W4', 'SL_mix_W5', 'SL_unica']
C6R_EXTRA = ['MZFSL_40c81f7198', 'MZFSL_0042ba907d', 'MZFSL_9da8d09b4b']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ lambda of Mozaffari tables (from their cassandra_tables dict)
EMP_PAYLOAD = ['employee.first_name', 'employee.last_name', 'employee.birth_date', 'employee.gender', 'employee.timepoint',
               'employee.salaries[]', 'employee.titles[]']


def mzf_lambda(cid):
    out = []
    for t, info in SP['configurations'][cid]['tables'].items():
        nk = [c.split(':')[0].strip().lower() for c in info['NonKeyCols']]
        if t == 'Employees':
            cols = set(EMP_PAYLOAD) | {f'ref:{c.split("_")[0]}.department[]' for c in nk if c.endswith('dept_no')}
            out.append(('employees', 'employee', (), frozenset(cols)))
        elif t == 'Departments':
            cols = {'department.dept_name'} | {f'ref:{c.split("_")[0]}.employee[]' for c in nk if c.endswith('emp_no')}
            out.append(('departments', 'department', (), frozenset(cols)))
        else:                                                     # copy tables  <Main>_<Rel>_<Second>
            main, rel, second = t.split('_')
            rel = rel.lower()
            if main == 'Employees':
                out.append((rel, 'department', ('employee',), frozenset(EMP_PAYLOAD + [f'{rel}.interval'])))
            else:
                out.append((rel, 'employee', ('department',), frozenset(['department.dept_name', f'{rel}.interval'])))
    return frozenset(out)


# ------------------------------------------------------------------ lambda of SchemaLens tables (V9 canonical specs)
def sl_col(ent, c):
    m = {'employee.first_name': 'employee.first_name', 'employee.last_name': 'employee.last_name', 'department.dept_name': 'department.dept_name',
         'first_name': 'employee.first_name', 'last_name': 'employee.last_name', 'birth_date': 'employee.birth_date', 'gender': 'employee.gender',
         'hire_date': 'employee.timepoint', 'dept_name': 'department.dept_name'}
    if ent in ('works', 'manages'):
        if c in ('from_date', 'to_date'):
            return f'{ent}.interval'
        if c in ('employee_id',):
            return 'key:employee'
        if c in ('department_id',):
            return 'key:department'
    if ent in ('salaries', 'titles'):
        return f'employee.{ent}[]' if c not in ('employee_id',) else 'key:employee'
    return m.get(c, f'{ent}.{c}')


def sl_lambda(tables, ids):
    out = []
    for cid in ids:
        t = tables[cid]; ent = t['row_entity']
        anchor = {'department_id': 'department', 'employee_id': 'employee', 'id': {'works': 'works', 'manages': 'manages', 'employees': 'employee',
                                                                                  'departments': 'department', 'salaries': 'salaries', 'titles': 'titles'}[ent]}[t['partition'][0]]
        clus = tuple('row' if c == 'id' else c for c, _ in t['clustering'])
        out.append((ent, anchor, clus, frozenset(sl_col(ent, c) for c in t['columns'])))
    return frozenset(out)


def mzf_routes(cid):
    d = SP['configurations'][cid]['decisions']
    desc = {'Q1': ('Employees_Works_Departments by dept_no (1 read, all pages)', 'Departments.Works_emp_no set + 1 point read per element (serial)'),
            'Q2': ('Employees_Manages_Departments by dept_no', 'Departments.Manages_emp_no set + point reads'),
            'Q3': ('Departments_Manages_Employees by emp_no', 'Employees.Manages_dept_no set + point reads'),
            'Q4': ('Departments_Works_Employees by emp_no', 'Employees.Works_dept_no set + point reads')}
    return {q: desc[q][0] if d[q] == 'Den' else desc[q][1] for q in desc}


def equivalence():
    sl = {}
    for v in VARIANTS:
        pre = S4 / 'outputs_v2' / v / 'prebenchmark'
        tabs = json.loads((pre / 'TABLES.json').read_text()); hb = json.loads((pre / '09_hbench_v3.json').read_text())
        for h in hb:
            sl.setdefault(h['deployment_id'], {'tables': {c: tabs[c] for c in h['tables']}, 'routes': h['routes'], 'roles': []})
            sl[h['deployment_id']]['roles'].append(f'h{h["rank"]}({v})')
    for v in ('SL_mix_W2', 'SL_unica'):
        pre = S4 / 'ablation_C6R_v2' / v / 'prebenchmark'
        tabs = json.loads((pre / 'TABLES.json').read_text())
        for h in json.loads((pre / '09_hbench_v3.json').read_text()):
            if h['deployment_id'] in C6R_EXTRA:
                sl.setdefault(h['deployment_id'], {'tables': {c: tabs[c] for c in h['tables']}, 'routes': h['routes'], 'roles': []})
                sl[h['deployment_id']]['roles'].append(f'C6R_rank{h["rank"]}({v})')
    lam = {d: sl_lambda(x['tables'], list(x['tables'])) for d, x in sl.items()}
    lam.update({f'MZF_{c}': mzf_lambda(c) for c in SP['configurations']})
    rows = []
    for d, x in sl.items():
        for c in sorted(SP['configurations']):
            a, b = lam[d], lam[f'MZF_{c}']
            rows.append({'schemalens_deployment': d, 'roles': ';'.join(sorted(set(x['roles']))), 'mozaffari_config': c,
                         'mozaffari_roles': ';'.join(sorted([f'MZF({w})' for w, k in SP['MZF'].items() if k == c] + (['REF'] if c == 'RRRR' else []) + (['DEN'] if c == 'DDDD' else []))),
                         'lambda_equal': a == b,
                         'access_pattern_equal': all(('+' in x['routes'].get(q, '')) == (SP['configurations'][c]['decisions'][q] == 'Ref') for q in ('Q1', 'Q2', 'Q3', 'Q4') if q in x['routes']) and bool(x['routes']), 'tables_only_schemalens': len(a - b), 'tables_only_mozaffari': len(b - a),
                         'differing_routes': ';'.join(f"{q}: SL {x['routes'].get(q, '-')} | MZF {r}" for q, r in mzf_routes(c).items()),
                         'key_difference': 'SchemaLens copies only projected attributes (no salary/title history in copies) and stores TUML entities as flat '
                                           'row tables (archive); Mozaffari nests salary/title histories and references as sets in the entity tables'})
    with (HERE / 'EQUIVALENCE.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (HERE / 'LAMBDA.json').write_text(json.dumps({k: sorted([list(t[:3]) + [sorted(t[3])] for t in v]) for k, v in lam.items()}, indent=1, sort_keys=True) + '\n')
    mzf_roles = sorted(set(SP['MZF'].values()))
    measured = {'schemalens': {d: {'roles': sorted(set(x['roles'])), 'tables': sorted(x['tables']), 'scales': 'SF1 only (C6-R ablation, arm A)' if d in C6R_EXTRA else 'all measured scales'}
                               for d, x in sl.items()},
                'mozaffari': {c: {'decisions': SP['configurations'][c]['decisions'], 'roles': [r for r in [f'MZF({w})' for w, k in SP['MZF'].items() if k == c] + (['REF'] if c == 'RRRR' else []) + (['DEN'] if c == 'DDDD' else [])],
                                  'cql_sha256': sha(HERE / 'configs' / c / 'generated.cql')} for c in sorted(SP['configurations'])},
                'aa_copies': [f'{d}_AA' for d in sl if d not in C6R_EXTRA] + [f'MZF_{c}_AA' for c in mzf_roles],
                'dedup_by_lambda': 'no SchemaLens deployment has the lambda of a Mozaffari configuration (EQUIVALENCE.csv); nothing merged',
                'identical_schema_mixes': [r['schemalens_deployment'] + '=' + r['mozaffari_config'] for r in rows if r['lambda_equal']],
                'access_pattern_equal_pairs': [r['schemalens_deployment'] + '~' + r['mozaffari_config'] for r in rows if r['access_pattern_equal']],
                'access_pattern_rule': 'per query: single-table read <-> Mozaffari denormalized; read + per-row point lookups <-> Mozaffari referencing',
                'h1': {v: json.loads((S4 / 'outputs_v2' / v / 'prebenchmark/12_frozen_manifest.json').read_text())['hbench_ids'][0] for v in VARIANTS},
                'MZF': SP['MZF'], 'REF': 'RRRR', 'DEN': 'DDDD'}
    (HERE / 'MEASURED_SET.json').write_text(json.dumps(measured, indent=1, sort_keys=True) + '\n')
    print('equal lambdas:', measured['identical_schema_mixes'], 'access-pattern pairs:', measured['access_pattern_equal_pairs'], '| SL deployments', len(sl), '| A/A', len(measured['aa_copies']))


def prereg():
    out = HERE / 'PREREGISTRATION_MZF.json'
    draft = json.loads((S4 / 'PREREGISTRATION_MZF_DRAFT.json').read_text())
    frozen = {v: {'FROZEN.sha256': sha(S4 / 'outputs_v2' / v / 'prebenchmark/FROZEN.sha256'),
                  'hbench': json.loads((S4 / 'outputs_v2' / v / 'prebenchmark/12_frozen_manifest.json').read_text())['hbench_ids']} for v in VARIANTS}
    reg = {**{k: v for k, v in draft.items() if k != 'status'}, 'status': 'PREREGISTERED_BEFORE_ANY_MEASUREMENT',
           'created_utc': datetime.now(timezone.utc).isoformat(), 'design_freeze': 'step04 outputs_v2 (EMENDA-B)', 'frozen_v2': frozen,
           'H_Hbench_h1': {v: {'H': frozen[v]['hbench'], 'H_bench': frozen[v]['hbench'], 'h1': frozen[v]['hbench'][0]} for v in VARIANTS},
           'measured_set': json.loads((HERE / 'MEASURED_SET.json').read_text()),
           'measured_set_sha256': sha(HERE / 'MEASURED_SET.json'), 'equivalence_sha256': sha(HERE / 'EQUIVALENCE.csv'), 'lambda_sha256': sha(HERE / 'LAMBDA.json'),
           'mozaffari_space_sha256': sha(HERE / 'MZF_SPACE.json'),
           'analyses': {'primary': "(a) h1(Wi) vs MZF(Wi) by the H1 criterion; (b) regret of h1 and MZF(Wi) within H u Omega_MZF(16) u C6-R",
                        'preservation_within_H': 'TRIVIAL (|H| = 1 in every variant; GATE 04)', 'robustness_representative': 'SL-unica',
                        'sl_mix_W1_under_updates': 'NOT_MAINTAINABLE (never reported as measured)', 'c6r': 'ablation arm only (SF1, arm A), not in H1'},
           'arms': {'A': 'sl_scales_tsdb_rf3 cluster (3 nodes, 4.1.12 digest 25f6a4d5..., RF3 NetworkTopologyStrategy dc1:3, LOCAL_QUORUM, swap off)',
                    'R': 'new 3-node cluster, Cassandra 4.1.1 (digest recorded at pull), RF1 SimpleStrategy, LOCAL_ONE (their code, G6)',
                    'B': 'same 4.1.1 cluster as R with the arm A configuration (RF3 dc1:3, LOCAL_QUORUM), SF1 only'},
           'client': 'one Python client for all deployments: cassandra-driver 3.30.1, prepared statements, fetch_size 5000, every page iterated, '
                     'stateful oracle on every timed answer; referencing joins serial, as in their code; arm R sensitivity AS_PUBLISHED_FIRST_PAGE '
                     '(simple statements, first page only); their original scripts are not runnable against the generated DDL (keyspace placeholder, '
                     'hand-edited table names, JSON-text sets) - documented, not executed',
           'state_reset': 'U1/U2 effects are undone after each run by their exact inverse (set removal / previous dept_name in every copy), outside the timer; '
                          'the stateful oracle verifies the restored state',
           'protocols': {'schemalens_arm_A': '5 repetitions, cold restart before each, counterbalanced and interleaved deployment order, flush gate, isolation guard, '
                                             'per repetition: 1 warm-up round, then 3 measured rounds over the fixed instance pools (Step 02) - Q1/Q2/U2 all departments, '
                                             'Q3/Q4/U1 30 instances; REDUCED_ROUNDS: 5 repetitions x 3 executions per operation if a smoke execution exceeds 10 s',
                         'mozaffari': '100-operation sequences of W1-W5 (Step 02, seed 20261130), 10 runs, total seconds including client time, per-operation times, serial throughput'},
           'budget': {'BUDGET_HOURS': 48, 'block_priority': ['A_SF1', 'R_SF1', 'C6R_SF1', 'B_SF1', 'ROBUSTNESS_SF1', 'A_SF4_H', 'A_SF10_H', 'A_SF10_V', 'A_SF2_H_SF6_H_SF8_H'],
                      'skip_rule': 'SKIPPED_BUDGET / SKIPPED_DISK (85%) by projection from the smoke and finished blocks'}}
    with out.open('x') as f:
        json.dump(reg, f, indent=1, sort_keys=True, default=str); f.write('\n')
    print('PREREGISTRATION_MZF.json', sha(out))


if __name__ == '__main__':
    {'equivalence': equivalence, 'prereg': prereg}[sys.argv[1]]()
