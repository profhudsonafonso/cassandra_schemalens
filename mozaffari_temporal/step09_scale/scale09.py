"""Review item 6 (offline part) - scale-dependent schema choices, no latency.

    .venv_mzf/bin/python step09_scale/scale09.py mozaffari    # their notebook with the intermittent TUML: 16 configs + choices per SF
    ../.venv/bin/python step09_scale/scale09.py schemalens     # SchemaLens Stage 7/8 V3 (unmodified) on the SF statistics
Mozaffari side: Step 01 showed that the published TUML (Works/Manages: dur=durable, freq=single) yields copy tables keyed
(dept_no, emp_no), which overwrite the repeated intervals created by horizontal scaling. Their own model expresses repeated
intervals as freq=intermittent; their notebook then adds <Rel>_StartTime to the clustering key (cell 10, durable/intermittent branch).
The ONLY change is that flag in a copy of the TUML (TUML_intermittent.json); the notebook cells run unmodified. The configurations
of every SF > 1 use that TUML; per-SF data characteristics (TI measured in Step 01) feed their cost model.
SchemaLens side: the frozen v2 adapter is not modified; its in-memory state() is replaced at run time by the scaled state of the SF
(same construction, rows from lib01.scaled), so Stage 7/8 V3 sees the SF statistics (rows, partitions, widest partition, widths).
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import itertools
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
S5 = MT / 'step05_mozaffari_space'
SCALES = ['SF1', 'SF2_H', 'SF4_H']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ Mozaffari (their notebook, intermittent TUML)
def mozaffari():
    import matplotlib
    matplotlib.use('Agg')
    sys.path.insert(0, str(S5)); import space05 as SP5
    tuml = json.loads((SP5.INP / 'TUML_class_diagram.json').read_text())
    for e in tuml:
        if e.get('uml_entity_type') == 'relation' and e['relation_name'] in ('Works', 'Manages'):
            e['temporal']['freq'] = 'intermittent'
    tp = HERE / 'TUML_intermittent.json'; tp.write_text(json.dumps(tuml, indent=1) + '\n')

    def run(query_path, data_path, forced, workdir):
        src = SP5.cells(); ns = {'__name__': '__main__'}; cwd = os.getcwd()
        Path(workdir).mkdir(parents=True, exist_ok=True); os.chdir(workdir)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                for i, c in enumerate(src):
                    if i == 1:
                        c = f"uml_path = r'{tp}'\ndata_path = r'{data_path}'\nquery_path = r'{query_path}'\n"
                    if i == 20 and forced is not None:
                        ns['get_referencing_cost'] = lambda rel, main, other, _f=forced: 0.0 if _f[(rel, other, main)] == 'Ref' else 1.0
                        ns['get_denormalization_cost'] = lambda rel, main, other, _f=forced: 1.0 if _f[(rel, main, other)] == 'Ref' else 0.0
                    exec(compile(c, f'notebook_cell_{i}', 'exec'), ns)
        finally:
            os.chdir(cwd)
            import matplotlib.pyplot as plt
            plt.close('all')
        return ns

    configs = {}
    for combo in itertools.product(('Den', 'Ref'), repeat=4):
        dec = {q: d for (q, *_), d in zip(SP5.DIRS, combo)}
        forced = {(r, m, s): dec[q] for q, r, m, s in SP5.DIRS}; cid = SP5.label(dec)
        ns = run(SP5.WFILES['W3'], SP5.INP / 'data_characteristics.json', forced, HERE / 'configs_intermittent' / cid)
        assert SP5.decisions_of(ns) == dec, cid
        cql = ns['create_cql_code'](ns['cassandra_tables']) + '\n'
        (HERE / 'configs_intermittent' / cid / 'generated.cql').write_text(cql)
        configs[cid] = {'decisions': dec, 'cql_sha256': hashlib.sha256(cql.encode()).hexdigest(),
                        'tables': {t: {k: sorted(v) if isinstance(v, set) else v for k, v in info.items()} for t, info in ns['cassandra_tables'].items()}}
    rows = []
    for s in SCALES:
        dc = S5 / 'data_characteristics' / f'{s}.json'
        for w, f in SP5.WFILES.items():
            for tuml_kind in ('published (durable/single)', 'intermittent'):
                if tuml_kind.startswith('published'):
                    ns = SP5.run_notebook(f, dc, None, workdir=HERE / 'cost_runs' / s / w / 'published')
                else:
                    ns = run(f, dc, None, HERE / 'cost_runs' / s / w / 'intermittent')
                cid = SP5.label(SP5.decisions_of(ns))
                rows.append({'scale': s, 'mix': w, 'tuml': tuml_kind, 'MZF_config': cid, 'denormalized_directions': cid.count('D'),
                             'TI_Works': json.loads(dc.read_text())['AvgTempInst(Works)']})
    with (HERE / 'MZF_CHOICES_BY_SCALE.csv').open('w', newline='') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    pk = {cid: {t: v['partKey'] + v['CKey'] for t, v in c['tables'].items() if '_' in t} for cid, c in configs.items()}
    (HERE / 'MZF_INTERMITTENT_SPACE.json').write_text(json.dumps({'configurations': configs, 'tuml_sha256': sha(tp), 'copy_table_keys': pk}, indent=1, sort_keys=True) + '\n')
    for r in rows:
        print(r['scale'], r['mix'], r['tuml'][:12], r['MZF_config'])
    print('copy keys DDDD:', pk['DDDD'])


# ------------------------------------------------------------------ SchemaLens Stage 7/8 V3 on the SF statistics
def schemalens():
    sys.path.insert(0, str(MT / 'step04_prebenchmark_v3')); sys.path.insert(0, str(MT / 'step01_dataset'))
    import lib01 as L
    import run04_v2 as R4  # noqa: F401  (sets up the V3 import path exactly as the frozen run)
    import adapter_mzf_v2 as AD
    out = {}
    for s in SCALES:
        mode, k = ('horizontal', 1) if s == 'SF1' else (('horizontal' if s.endswith('_H') else 'vertical'), int(s[2:].split('_')[0]))
        T = {t: L.parse_table(t) for t in L.DUMPS}
        st = {'departments': {AD.dept_int(d): {'id': AD.dept_int(d), 'dept_name': n} for d, n in L.scaled('departments', T['departments'], mode, k)},
              'employees': {e: {'id': e, 'first_name': fn, 'last_name': ln, 'birth_date': b, 'gender': g, 'hire_date': h}
                            for e, b, fn, ln, g, h in L.scaled('employees', T['employees'], mode, k)}}
        for ent, tab, cols in (('works', 'dept_emp', ('employee_id', 'department_id', 'from_date', 'to_date')),
                               ('manages', 'dept_manager', ('employee_id', 'department_id', 'from_date', 'to_date')),
                               ('salaries', 'salaries', ('employee_id', 'salary', 'from_date', 'to_date')),
                               ('titles', 'titles', ('employee_id', 'title', 'from_date', 'to_date'))):
            rows = {}
            for i, r in enumerate(L.scaled(tab, T[tab], mode, k), 1):
                d = dict(zip(cols, r)); d['id'] = i
                if 'department_id' in d:
                    d['department_id'] = AD.dept_int(d['department_id'])
                rows[i] = d
            st[ent] = rows
        AD._STATE.clear(); AD._STATE.update(st)
        out[s] = {}
        for v in ('SL_mix_W1', 'SL_mix_W2', 'SL_mix_W3', 'SL_mix_W4', 'SL_mix_W5', 'SL_unica'):
            pre = HERE / 'stage78_by_scale' / s / v
            R4.stage78(v, pre)
            hb = json.loads((pre / '12_frozen_manifest.json').read_text())['hbench_ids']
            frozen = json.loads((MT / 'step04_prebenchmark_v3/outputs_v2' / v / 'prebenchmark/12_frozen_manifest.json').read_text())['hbench_ids']
            out[s][v] = {'hbench': hb, 'h1': hb[0] if hb else None, 'frozen_sf1_h1': frozen[0], 'h1_changes_vs_frozen': (hb[0] if hb else None) != frozen[0],
                         'entity_counts': {e: len(x) for e, x in st.items()}}
            print(s, v, hb, 'changes' if out[s][v]['h1_changes_vs_frozen'] else 'same')
        del st
    (HERE / 'SL_CHOICES_BY_SCALE.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    {'mozaffari': mozaffari, 'schemalens': schemalens}[sys.argv[1]]()
