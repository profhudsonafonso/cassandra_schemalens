"""Step 07 - Mozaffari Def. 5 cost of each of the 16 configurations per mix, with THEIR cost functions (notebook, unmodified).

    .venv_mzf/bin/python step07_analysis/costs07.py  -> out/MZF_DEF5_COST.json
cost(config, W) = sum over the 4 directions (r, main -> second) of den_cost(r, main, second) if Den else ref_cost(r, second, main)
(the same argument convention as their Algorithm 2 call site, see step05 space05.py).
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; MT = HERE.parent
sys.path.insert(0, str(MT / 'step05_mozaffari_space'))
import space05 as S5
SP = json.loads((MT / 'step05_mozaffari_space/MZF_SPACE.json').read_text())
out = {}
for w, f in S5.WFILES.items():
    ns = S5.run_notebook(f, S5.INP / 'data_characteristics.json', None, workdir=HERE / 'out' / 'cost_runs' / w)
    dirc = {q: {'Den': float(ns['get_denormalization_cost'](r, m, s)), 'Ref': float(ns['get_referencing_cost'](r, s, m))} for q, r, m, s in S5.DIRS}
    out[w] = {c: sum(dirc[q][v['decisions'][q]] for q in dirc) for c, v in SP['configurations'].items()}
    out[w + '_directions'] = dirc
    best = min(SP['configurations'], key=lambda c: out[w][c])
    print(w, 'cost-min', best, 'their choice', SP['MZF'][w], dirc)
(HERE / 'out').mkdir(exist_ok=True)
(HERE / 'out' / 'MZF_DEF5_COST.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
