"""Step 00 evidence harness: executes the UNMODIFIED code cells of the Mozaffari et al. notebook
(source/mzf_code/mapping-strategy/Convert-TUML_to_SDG_to_CssandraTables.ipynb, commit recorded in MZF_CONTRACT.json) on the
Employee inputs, once per workload W1-W5, and records the SDG edges, the tables and the generated CQL.

    .venv_mzf/bin/python step00_contract/run_mzf_notebook.py

Only the input paths of cell 1 are replaced (the notebook asks the user to edit them, mapping-strategy/README.md); every other
cell is executed byte-for-byte. Matplotlib uses the non-interactive Agg backend (plt.show is a no-op) and the SDG drawing
(graph.pdf, written by the notebook into the current directory) is produced inside outputs/<Wi>/. This is NOT a reimplementation.
W5 is executed twice: with the published input file (as-is) and with a case-normalised copy of its keys (DIAGNOSTIC ONLY, labelled),
because the published W5 file uses 'Q_'/'U_'/'U_DepartmentS' keys that the notebook looks up as 'q_'/'u_'/'u_Departments'.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import traceback
from pathlib import Path

import matplotlib
matplotlib.use('Agg')

HERE = Path(__file__).resolve().parent
MZF = HERE.parent / 'source/mzf_code'
NB = MZF / 'mapping-strategy/Convert-TUML_to_SDG_to_CssandraTables.ipynb'
INP = MZF / 'mapping-strategy/inputs/employee_inputs'
OUT = HERE / 'outputs'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cells():
    nb = json.loads(NB.read_text())
    return [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']


def run(label, query_path):
    d = OUT / label
    d.mkdir(parents=True, exist_ok=False)                      # never overwrite earlier evidence
    src = cells()
    ns = {'__name__': '__main__'}
    buf = io.StringIO(); status = 'OK'; err = None
    cwd = os.getcwd(); os.chdir(d)
    try:
        with contextlib.redirect_stdout(buf):
            for i, c in enumerate(src):
                if i == 1:                                      # cell 1 = the three input paths (user-edited by design)
                    c = (f"uml_path = r'{INP / 'TUML_class_diagram.json'}'\n"
                         f"data_path = r'{INP / 'data_characteristics.json'}'\n"
                         f"query_path = r'{query_path}'\n")
                exec(compile(c, f'notebook_cell_{i}', 'exec'), ns)
    except Exception as e:                                      # noqa: BLE001 - recorded as evidence
        status = 'ERROR'; err = ''.join(traceback.format_exception_only(type(e), e)).strip()
        (d / 'traceback.txt').write_text(traceback.format_exc())
    finally:
        os.chdir(cwd)
        import matplotlib.pyplot as plt
        plt.close('all')
    (d / 'stdout.txt').write_text(buf.getvalue())
    rec = {'label': label, 'query_path': str(Path(query_path).relative_to(HERE.parent)) if str(query_path).startswith(str(HERE.parent)) else str(query_path),
           'query_file_sha256': sha(query_path), 'status': status, 'error': err}
    if status == 'OK':
        g = ns['graph_result']
        rec['sdg_edges'] = {k: v for k, v in g.items()}
        rec['decisions'] = {k.split(',')[0] + ' ' + v['src'] + '->' + (v['dest'][4:] if v['dest'].startswith('tmp_') else v['dest']): k.split(',')[1]
                            for k, v in g.items() if not k.endswith('Denorm_key')}
        rec['tables'] = {t: {k: sorted(v) if isinstance(v, set) else v for k, v in info.items()} for t, info in ns['cassandra_tables'].items()}
        cql = ns['create_cql_code'](ns['cassandra_tables'])
        (d / 'generated.cql').write_text(cql + '\n'); rec['cql_sha256'] = sha(d / 'generated.cql')
        # cost terms exactly as the notebook computes them (its own functions)
        costs = {}
        for r, e in ns['edges'].items():
            for main, second in ((e['lSide'], e['rSide']), (e['rSide'], e['lSide'])):
                costs[f'{r} {main}->{second}'] = {'ref_cost': ns['get_referencing_cost'](r, second, main), 'den_cost': ns['get_denormalization_cost'](r, main, second)}
        rec['costs'] = costs
    (d / 'result.json').write_text(json.dumps(rec, indent=1, default=str) + '\n')
    return rec


def main():
    OUT.mkdir(exist_ok=True)
    res = {}
    for w in ('W1', 'W2', 'W3', 'W4', 'W5'):
        res[w] = run(w, INP / f'operations_frequency_{w}.json')
    # diagnostic-only W5 with case-normalised keys (published file unchanged)
    raw = json.loads((INP / 'operations_frequency_W5.json').read_text())
    fix = {'Q_Works_Departments': 'q_Works_Departments', 'Q_Manages_Departments': 'q_Manages_Departments', 'Q_Works_Employees': 'q_Works_Employees',
           'Q_Manages_Employees': 'q_Manages_Employees', 'U_Employees': 'u_Employees', 'U_DepartmentS': 'u_Departments'}
    norm = HERE / 'extracted/operations_frequency_W5_KEYCASE_NORMALISED_DIAGNOSTIC.json'
    if not norm.exists():
        norm.write_text(json.dumps({fix[k]: v for k, v in raw.items()}, indent=1) + '\n')
    res['W5_keycase_normalised_DIAGNOSTIC'] = run('W5_keycase_normalised_DIAGNOSTIC', norm)
    (OUT / 'SUMMARY.json').write_text(json.dumps({k: {'status': v['status'], 'error': v['error'], 'decisions': v.get('decisions')} for k, v in res.items()}, indent=1) + '\n')
    for k, v in res.items():
        print(k, v['status'], v['error'] or '', v.get('decisions'))


if __name__ == '__main__':
    main()
