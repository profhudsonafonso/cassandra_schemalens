"""Step 00 - builds MZF_CONTRACT.json (Mozaffari et al., TKDE 38(8):4897-4908, 2026; Employee dataset) with evidence per field.

    python step00_contract/build_contract.py
Every field is {value, status, evidence[, note]} with status in
  EVIDENCED   stated by the paper and/or their code (evidence = pdf page/section or file:line)
  DIVERGENT   paper and code disagree; for reproduction THE CODE PREVAILS (rule of the prompt) and the divergence is reported
  INFERRED    not stated; derived from evidence (the derivation is in the note) - never used silently
  UNKNOWN     not available in the paper nor in the code; gate items are listed in GATE_ITEMS
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
MZF = MT / 'source/mzf_code'
Q = 'experiments/Employee/queries'
INP = 'mapping-strategy/inputs/employee_inputs'
NBX = 'step00_contract/extracted/notebook_cells.py'           # notebook cells extracted 1:1 (line numbers below refer to it)
PDF = 'source/mozaffari2026_tkde.pdf'


def F(value, status, *evidence, note=None):
    d = {'value': value, 'status': status, 'evidence': list(evidence)}
    if note:
        d['note'] = note
    return d


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    nb = {w: json.loads((HERE / f'outputs/{w}/result.json').read_text()) for w in ('W1', 'W2', 'W3', 'W4', 'W5', 'W5_keycase_normalised_DIAGNOSTIC')}
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=MZF, capture_output=True, text=True).stdout.strip()
    files = {str(p.relative_to(MZF)): sha(p) for p in sorted(MZF.rglob('*')) if p.is_file() and '.git' not in p.parts}
    C = {
        'paper': F({'authors': 'M. Mozaffari, A. Dignös, O. Kahramanoğulları, J. Gamper', 'title': 'Automated Transformation of Temporal Conceptual Models Into Cassandra Schemas',
                    'venue': 'IEEE TKDE 38(8):4897-4908, 2026', 'pdf_sha256': sha(MT / PDF)}, 'EVIDENCED', f'{PDF} p.4897'),
        'code': F({'url': 'https://gitlab.inf.unibz.it/dbs/TemporalUMLtoCassandra/', 'commit': commit, 'clone': 'source/mzf_code (read-only)', 'files_sha256': files},
                  'EVIDENCED', 'git rev-parse HEAD in source/mzf_code'),
        # ------------------------------------------------------------------ TUML
        'tuml': {
            'Departments': F({'pk': 'dept_no', 'attributes': {'dept_no': 'String', 'dept_name': 'String'}, 'temporal': False}, 'EVIDENCED',
                             f'{INP}/TUML_class_diagram.json:3-15 (block starting at class_name, line 4)', f'{PDF} p.4905 §V-A ("a non-temporal class, Department")'),
            'Employees': F({'pk': 'emp_no', 'attributes': {'emp_no': 'String', 'first_name': 'String', 'last_name': 'String', 'birth_date': 'Date', 'gender': 'String',
                                                           'salaries': 'integer <<Temporal>>{Dur=durable, Freq=intermittent}', 'titles': 'String <<Temporal>>{Dur=durable, Freq=intermittent}'},
                            'class_stereotype': '<<Temporal>>{Dur=instantaneous, Freq=single}'}, 'DIVERGENT',
                           f'{INP}/TUML_class_diagram.json:16-52 (block starting at class_name, line 17)', f'{PDF} p.4905 §V-A ("a temporal class, Employee, with eight attributes, among which Salaries and Titles are temporal and recorded using time intervals")',
                           note='code TUML has 7 attributes, the paper says 8; test_db.employees also has hire_date (absent from the code TUML). The class stereotype '
                                'instantaneous/single adds a column Employees_TimePoint (generated DDL) whose source value is not documented (UNKNOWN; hire_date is a candidate)'),
            'Works': F({'type': 'LifespanCR', 'lSide': 'Departments', 'rSide': 'Employees', 'LC': '*', 'RC': '*', 'temporal': {'Dur': 'durable', 'Freq': 'single'}},
                       'EVIDENCED', f'{INP}/TUML_class_diagram.json:66-79 (relation_name, line 67)', f'{PDF} p.4905 §V-A ("Work with snapshot cardinality one-to-many and lifespan cardinality many-to-many")',
                       note='the code models only the lifespan cardinality (*:*); the snapshot cardinality 1:N is not an input of the cost model'),
            'Manages': F({'type': 'LifespanCR', 'lSide': 'Departments', 'rSide': 'Employees', 'LC': '*', 'RC': '*', 'temporal': {'Dur': 'durable', 'Freq': 'single'}},
                         'EVIDENCED', f'{INP}/TUML_class_diagram.json:53-65 (relation_name, line 54)', f'{PDF} p.4905 §V-A ("Manage with snapshot cardinality one-to-one and lifespan cardinality many-to-many")'),
            'test_db_mapping': F({'employees': 'Employees (scalar attributes)', 'salaries': 'Employees.salaries (set of (salary, from_date, to_date))',
                                  'titles': 'Employees.titles (set of (title, from_date, to_date))', 'departments': 'Departments', 'dept_emp': 'Works (from_date, to_date)',
                                  'dept_manager': 'Manages (from_date, to_date)'}, 'INFERRED',
                                 f'{PDF} p.4905 §V-A (6 tables, Salaries/Titles temporal)', 'source/mzf_code/appendix-query-scenarios.pdf (works.from_date, manages.from_date)',
                                 f'{Q}/W1_QueryPlans.py:54 (works_StartTime/works_EndTime)',
                                 note='no loading code is published; the mapping follows from attribute names. Sentinel 9999-01-01 handling: UNKNOWN'),
        },
        'data_characteristics': F({'RC(Employees->Departments, Works)': 1, 'RC(Departments->Employees, Works)': 36845, 'RC(Employees->Departments, Manages)': 1,
                                   'RC(Departments->Employees, Manages)': 3, 'TI(Works)': 1, 'TI(Manages)': 1, 'TI(Employees)': 1}, 'EVIDENCED',
                                  f'{INP}/data_characteristics.json:1-8', f'{PDF} p.4905 Table III',
                                  note='36845 = |dept_emp| 331603 / 9 departments (lifespan cardinality); identical in paper and code'),
        # ------------------------------------------------------------------ workload
        'operations': {
            'Q1': F({'text': 'SELECT employees.first_name, employees.last_name, works.from_date, works.to_date FROM employees.works.departments WHERE dept_no = ?',
                     'direction': 'Departments -> Employees (Works)', 'returns': 'first_name, last_name, works interval', 'history': 'all intervals ever (no current-only filter)',
                     'parameter': 'dept_no uniform from 9 departments (sample-data/dept_no.txt)'}, 'EVIDENCED', 'source/mzf_code/appendix-query-scenarios.pdf §A',
                    f'{Q}/W1_QueryPlans.py:52-55', f'{Q}/W1_QueryPlans.py:44-45'),
            'Q2': F({'text': 'SELECT employees.first_name, employees.last_name, manages.from_date, manages.to_date FROM employees.manages.departments WHERE dept_no = ?',
                     'direction': 'Departments -> Employees (Manages)', 'history': 'all intervals', 'parameter': 'dept_no uniform from 9'}, 'EVIDENCED',
                    'source/mzf_code/appendix-query-scenarios.pdf §A', f'{Q}/W1_QueryPlans.py:57-60'),
            'Q3': F({'text': 'SELECT departments.dept_name, manages.from_date, manages.to_date FROM depatments.manages.employees WHERE emp_no = ?',
                     'direction': 'Employees -> Departments (Manages)', 'history': 'all intervals', 'parameter': 'emp_no uniform from the 24 managers (sample-data/emp_no_manager.txt)'},
                    'EVIDENCED', 'source/mzf_code/appendix-query-scenarios.pdf §A', f'{Q}/W1_QueryPlans.py:63-66'),
            'Q4': F({'text': 'SELECT departments.dept_name, works.from_date, works.to_date FROM depatments.works.employees WHERE emp_no = ?',
                     'direction': 'Employees -> Departments (Works)', 'history': 'all intervals', 'parameter': 'emp_no uniform from 300024 employees (sample-data/emp_no.txt)'},
                    'EVIDENCED', 'source/mzf_code/appendix-query-scenarios.pdf §A', f'{Q}/W1_QueryPlans.py:69-72',
                    note='under referencing the code returns only dept_name (point read per referenced department); the interval is in the reference set and is not returned (W2_QueryPlans.py:69-76)'),
            'U1': F({'text': 'UPDATE employees SET salaries = salaries + {(new_salary, from_date, to_date)} WHERE emp_no = ?',
                     'value': 'randint(1000, 100000); from 6/1/1999 to 5/31/2000 (constant), stored as a JSON text element',
                     'parameter': 'W2-W4: emp_no from the 24 MANAGERS list; W5: from all 300024 employees', 'unseeded': True}, 'DIVERGENT',
                    'source/mzf_code/appendix-query-scenarios.pdf §A ("Update a given employee")', f'{Q}/W2_QueryPlans.py:79-90', f'{Q}/W5_QueryPlans.py:50-53',
                    note='paper: "a given employee"; code samples managers only in W2-W4. Propagation per workload: see execution_plans'),
            'U2': F({'text': 'UPDATE departments SET dept_name = ? WHERE dept_no = ?', 'value': '10 random chars [A-Z0-9]', 'parameter': 'dept_no uniform from 9'}, 'EVIDENCED',
                    'source/mzf_code/appendix-query-scenarios.pdf §A', f'{Q}/W2_QueryPlans.py:94-100'),
        },
        'mixes': {
            'model_input_frequencies': F({w: json.loads((MZF / f'{INP}/operations_frequency_{w}.json').read_text()) for w in ('W1', 'W2', 'W3', 'W4', 'W5')}, 'EVIDENCED',
                                         *[f'{INP}/operations_frequency_{w}.json' for w in ('W1', 'W2', 'W3', 'W4', 'W5')],
                                         note='key semantics from the notebook cost functions: q_<rel>_<class> = read in direction <class> -> other side (q_Works_Departments = Q1, '
                                              'q_Manages_Departments = Q2, q_Manages_Employees = Q3, q_Works_Employees = Q4); u_<class> = update of <class> (U1 Employees, U2 Departments)'),
            'executed_counts_per_100': F({'W1': {'Q1': 18, 'Q2': 24, 'Q3': 34, 'Q4': 24}, 'W2': {'Q1': 14, 'Q2': 18, 'Q3': 26, 'Q4': 22, 'U1': 15, 'U2': 5},
                                          'W3': {'Q1': 12, 'Q2': 12, 'Q3': 16, 'Q4': 10, 'U1': 17, 'U2': 33}, 'W4': {'Q1': 3, 'Q2': 6, 'Q3': 7, 'Q4': 4, 'U1': 47, 'U2': 33},
                                          'W5': {'U1': 80, 'U2': 20}}, 'DIVERGENT',
                                         f'{Q}/W1_QueryPlans.py:78-81', f'{Q}/W2_QueryPlans.py:108-113', f'{Q}/W3_QueryPlans.py:120-125', f'{Q}/W4_QueryPlans.py:110-115', f'{Q}/W5_QueryPlans.py:68-69',
                                         note='the scripts give Q3 (Manages E->D) the count of q_Works_Employees (Q4 semantics) and Q4 (Works E->D) the count of q_Manages_Employees, '
                                              'in all five workloads: the EXECUTED mixture swaps Q3/Q4 relative to the mixture used by the cost model. Read/update split 100/0, 80/20, 50/50, '
                                              '20/80, 0/100 agrees with the paper (p.4905 §V-A)'),
            'generator': F({'procedure': 'fixed count per operation, random.shuffle of the 100-element list, parameters drawn with random.sample per call', 'seed': 'NONE (unseeded)'},
                           'EVIDENCED', f'{Q}/W2_QueryPlans.py:107-131', f'{Q}/W1_QueryPlans.py:41-49',
                           note='no seed exists in the code; "same seed" cannot be reproduced. A fixed, declared seed must be chosen by us (gate item)'),
            'W5_input_bug': F('operations_frequency_W5.json uses keys Q_*/U_*/U_DepartmentS; the notebook looks up q_*/u_* -> KeyError: q_Manages_Employees', 'EVIDENCED',
                              f'{INP}/operations_frequency_W5.json:2-8', f'{NBX}:69', 'step00_contract/outputs/W5/traceback.txt'),
        },
        # ------------------------------------------------------------------ schemas
        'cost_model': F({'referencing(r, main->second)': 'RC((second,main),r) * TI(r) * q_<r>_<second>', 'denormalization(r, main->second)': '(1 + RC((main,second),r) * TI(main)) * u_<main>',
                         'rule': 'Ref if den >= ref (ties -> referencing), else Denorm'}, 'EVIDENCED', f'{NBX}:67-110', f'{PDF} p.4902 Definition 5, Proposition 1'),
        'selected_schemas_by_their_code': F({w: {'decisions': nb[w].get('decisions'), 'status': nb[w]['status'], 'error': nb[w]['error'],
                                                 'generated_cql': f'step00_contract/outputs/{w}/generated.cql' if nb[w]['status'] == 'OK' else None, 'costs': nb[w].get('costs')}
                                             for w in nb}, 'EVIDENCED', 'step00_contract/run_mzf_notebook.py (unmodified notebook cells; only the input paths of cell 1 set)',
                                            note='denormalized directions: W1 4, W2 3, W3 2, W4 1, W5 0 (W5 only with the key-case-normalised DIAGNOSTIC copy). Agrees with the paper '
                                                 '(p.4905: W2 three of four, W4 one of four) and with the plans executed by the scripts'),
        'executed_schema_ddl': F('NOT PUBLISHED', 'UNKNOWN', f'{Q}/W2_QueryPlans.py:73-76,82,87 (set<text> of JSON, json.loads)', 'step00_contract/outputs/W2/generated.cql (set<frozen<UDT>>)',
                                 note='the scripts use table names employees_works_depatments, depatments_manages_employees (typo, lower case) and reference/temporal sets holding JSON '
                                      'text; the notebook generates Employees_Works_Departments with set<frozen<UDT>>. The DDL actually executed was edited by hand and is not in the repository'),
        'baselines_REF_DEN': F({'REF': 'structurally = W5 schema (all referencing)', 'DEN': 'structurally = W1 schema (all denormalized)',
                                'plans_in_code': 'NOT PUBLISHED for Q1 under referencing, nor for U1/U2 propagation to all four copies under full denormalization'}, 'UNKNOWN',
                               f'{PDF} p.4905 Fig. 7, §V-B', 'grep "def run_" experiments/Employee/queries/*.py (no run_Q1_ref, no all-copies U1/U2)',
                               note='the Ref/Den columns of Fig. 7b / 8b cannot be reproduced from the published code without reimplementing those plans (needs authorization)'),
        'execution_plans': F({
            'referencing_join': 'client-side, SERIAL: one SELECT of the reference set, then one point SELECT per element (for loop)',
            'denormalized_read': 'one SELECT on the copy table',
            'U1_propagation': {'W2': 'base + Works copy (via works_dept_no) + Manages copy (via depatments_manages_employees)', 'W3': 'active definition (2nd run_U1) reads '
                               'depatments_works_employees / depatments_manages_employees, tables absent from the W3 schema, and uses [0][0] (first department only)',
                               'W4': 'base + Works copy (via works_dept_no)', 'W5': 'base only'},
            'U2_propagation': {'W2': 'base + depatments_manages_employees copies (via employees_manages_departments)', 'W3': 'base only', 'W4': 'base only', 'W5': 'base only'},
            'propagation_keyspace_bug': 'UPDATE employee_{keyspace_name}.employees_works_depatments (different keyspace prefix) in W2/W3/W4',
            'keyspace_placeholder_bug': '"{keyspace_name}" is inside plain (non-f) strings: the CQL sent contains the literal text {keyspace_name}; the scripts do not run as published'},
            'EVIDENCED', f'{Q}/W2_QueryPlans.py:69-100', f'{Q}/W3_QueryPlans.py:84-118', f'{Q}/W4_QueryPlans.py:57-105', f'{Q}/W1_QueryPlans.py:54'),
        # ------------------------------------------------------------------ execution
        'environment': F({'cpu': 'Intel Xeon E5-2667 v3 @ 3.20 GHz', 'ram': '94 GB', 'os': 'Ubuntu 20.04.5 LTS', 'cassandra': '4.1.1 official docker image', 'nodes': '3 on the same machine',
                          'python': '3.11.3'}, 'EVIDENCED', f'{PDF} p.4905 §V-A'),
        'replication_and_consistency': F({'replication': "SimpleStrategy, replication_factor 1 (experiments README)", 'consistency': 'driver default (not set in code)'}, 'DIVERGENT',
                                         'source/mzf_code/experiments/README.md ("CREATE KEYSPACE ... replication_factor: 1")', f'{PDF} p.4905 (three-node cluster; RF not stated)',
                                         note='the code prevails: RF1 on 3 nodes; the consistency is the cassandra-driver default for the (unpinned) driver version (LOCAL_ONE in 3.x)'),
        'client': F({'driver': 'cassandra-driver (version unpinned)', 'statements': 'simple string statements with literals (no prepared statements)', 'fetch_size': 'driver default (5000)',
                     'result_consumption': 'results of reads are NOT iterated: only the first page is fetched (Q1 copy ~36845 rows -> 1 page of 5000)', 'warmup': 'none',
                     'timer': 'time.time() around the whole 100-operation loop (client time, sampling and string building included)'}, 'EVIDENCED',
                    'source/mzf_code/experiments/README.md (pip install cassandra-driver)', f'{Q}/W1_QueryPlans.py:53-55,84-96', f'{PDF} p.4905 ("include the time required at the client side")'),
        'repetitions': F('mean of 10 runs; the 10-run procedure (process restarts, data reload between runs after updates) is not in the code', 'UNKNOWN',
                         f'{PDF} p.4905 §V-A ("average execution time over ten runs")', f'{Q}/W2_QueryPlans.py:137-142 (one run per script call)'),
        'space_measurement': F('NOT DESCRIBED (Table IV reports MB per workload and scaling factor)', 'UNKNOWN', f'{PDF} p.4907 Table IV'),
        'scaling': F({'vertical': 'replicate the data with different IDs and the same timestamps', 'horizontal': 'same IDs, different timestamps (subsequent and disjoint)', 'max_SF': 10,
                      'code': 'NOT PUBLISHED', 'schema_depends_on_SF': 'W3: 2 of 4 denormalized at SF1, 3 of 4 at SF4 (data characteristics per SF not published)'}, 'UNKNOWN',
                     f'{PDF} p.4906-4907 §V-D'),
        'paper_internal_consistency': F({'W1 Ref': 'Fig. 8b Q1 Ref 375.32 s x 18 Q1 = 6755.8 s ~ Fig. 7b 6752.03 (consistent)',
                                         'W1 Our': 'Fig. 8b Q1 Our 0.45 s x 18 = 8.1 s > Fig. 7b total 7.65 s (inconsistent)',
                                         'W5 Den': 'Fig. 8b U2 Den 392.62 s x 20 + U1 0.14 x 80 = 7863.6 s vs Fig. 7b 6912.15 s (inconsistent, -12%)'}, 'EVIDENCED',
                                        f'{PDF} p.4905 Fig. 7b, p.4906 Fig. 8b', f'{Q}/W1_QueryPlans.py:78', f'{Q}/W5_QueryPlans.py:68-69'),
    }
    C['GATE_ITEMS'] = [
        {'id': 'G1', 'item': 'REF/DEN baseline plans (Q1 under referencing; U1/U2 propagated to all copies under denormalization) are not in the published code', 'blocks': 'Fig. 7b Ref/Den reproduction (Step 06 arm R) and the REF/DEN contrasts',
         'options': 'A: reimplement them from Algorithm 2 + the published plan style (needs your authorization); B: reproduce only Our (MZF(Wi)); C: ask the authors'},
        {'id': 'G2', 'item': 'executed DDL and loading code are not published (JSON-text sets in scripts vs UDT sets in generated CQL; table names differ)', 'blocks': 'Step 01/05 materialization',
         'options': 'A: use the notebook-generated CQL (UDT) with a loader of ours; B: use JSON-text sets as the scripts imply; both declared'},
        {'id': 'G3', 'item': 'Q3/Q4 counts swapped between the cost-model input and the executed scripts', 'blocks': 'definition of W1-W5 for SchemaLens frequencies and for measurement',
         'options': 'A: follow the scripts (code prevails) for measurement and the JSON for MZF(Wi) as their tool does; B: use the JSON semantics everywhere'},
        {'id': 'G4', 'item': 'U1 targets only the 24 managers in W2-W4 (all employees in W5); W3 active U1 reads tables absent from the W3 schema and propagates to one department only', 'blocks': 'U1 semantics and oracle',
         'options': 'A: follow the code (managers; W3 as written would fail); B: paper semantics (any employee, propagate to every copy)'},
        {'id': 'G5', 'item': 'reads fetch only the first page (results never iterated)', 'blocks': 'oracle-checked measurement (SchemaLens protocol requires the complete answer)',
         'options': 'A: arm R as code (first page) + arm A complete answers; B: complete answers everywhere'},
        {'id': 'G6', 'item': 'RF1 (code) vs unspecified RF (paper); consistency = driver default; driver version unpinned', 'blocks': 'arm R configuration',
         'options': 'arm R: RF1 + driver default (code prevails); arm A: RF3/LOCAL_QUORUM as planned'},
        {'id': 'G7', 'item': 'no scaling code and no per-SF data characteristics', 'blocks': 'Step 01 scales and MZF(Wi, SF)', 'options': 'implement vertical/horizontal from §V-D (needs authorization), recompute RC/TI per SF'},
        {'id': 'G8', 'item': 'no seed; 10-run procedure and data reset between runs unknown', 'blocks': 'Step 02 generator, Step 06 repetitions', 'options': 'declare our seed and reload/reset policy'},
        {'id': 'G9', 'item': 'published W5 frequency file fails in their notebook (key case)', 'blocks': 'MZF(W5) via their code', 'options': 'use the case-normalised copy (diagnostic run gives all-referencing, as the paper says)'},
    ]
    (HERE / 'MZF_CONTRACT.json').write_text(json.dumps(C, indent=1, ensure_ascii=False, default=str) + '\n')
    n = sum(1 for _ in json.dumps(C).split('"status"')) - 1
    print('MZF_CONTRACT.json written;', n, 'fields with status;', len(C['GATE_ITEMS']), 'gate items; commit', commit[:12])


if __name__ == '__main__':
    main()
