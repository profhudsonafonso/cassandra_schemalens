"""Step 04 DIAGNOSTICS (not frozen, not preregistered): deterministic Stage 7/8 runs of the two correction options for the GATE 04 decision.
    python diag04.py -> diagnostics/<option>/<variant>/  + diagnostics/SUMMARY.json
A = only operations with f > 0 in the scenario + V9 routes.evaluate rule 'the written entity must be stored somewhere'
B = A + full-retention archive (one C0 base table per TUML entity) as mandatory canonical tables
B_C6R = B + the frozen C6-R ablation extension
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / 'methodology'))
from unified_stage7_v3 import guards
from unified_stage7_v3.provenance import dump, run_prebenchmark
import adapter_mzf_diag as AD

import sys as _s
OPTS = {'A': dict(active_only=True), 'B': dict(active_only=True, archive=True), 'B_C6R': dict(active_only=True, archive=True, c6r=True)}
if _s.argv[1:]:
    OPTS = {k: OPTS[k.replace('_v2', '')] for k in _s.argv[1:]}
summ = {}
for o, kw in OPTS.items():
    for v in AD.VARIANTS:
        out = HERE / 'diagnostics' / o / v
        if out.exists():
            raise SystemExit(f'{out} exists')
        with guards.firewall():
            canon = AD.build(v, **kw)
            man, complete, tr = run_prebenchmark(f'mozaffari_employees:{v}:DIAG_{o}', canon, out)
        dump(out / 'TABLES.json', canon['tables'])
        hb = json.loads((out / '09_hbench_v3.json').read_text())
        summ[f'{o}/{v}'] = {'complete': man['complete_deployments'], 'front': man['pareto_front_size'],
                            'hbench': [{'id': h['deployment_id'], 'tables': [canon['tables'][t]['name'] for t in h['tables']], 'routes': h['routes'],
                                        'axes': h['axes']} for h in hb]}
        print(o, v, 'complete', man['complete_deployments'], 'front', man['pareto_front_size'], 'HBench', man['hbench_ids'], flush=True)
dump(HERE / 'diagnostics' / ('SUMMARY.json' if not _s.argv[1:] else f"SUMMARY_{'_'.join(_s.argv[1:])}.json"), summ)
