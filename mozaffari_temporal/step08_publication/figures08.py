"""Step 08 - figures (PDF + PNG) from the Step 07 outputs. Static figures for print; every value is also in a LaTeX/CSV table.

    ../.venv/bin/python step08_publication/figures08.py
Palette: validated categorical order (dataviz reference instance, light surface): blue, orange, aqua, yellow, magenta, green.
Slots 2-5 sit below 3:1 contrast on white, so every series also carries a distinct marker shape and a direct label or legend,
and the numbers are in the tables (step08_publication/tables).
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
IN = HERE.parent / 'step07_analysis/out'
FIG = HERE / 'figures'
PAL = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17']
MARK = ['o', 's', '^', 'D', 'v', 'P']
INK, INK2, GRID = '#191919', '#666666', '#e6e6e6'
MIXES = ['W1', 'W2', 'W3', 'W4', 'W5']
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6,
                     'legend.frameon': False, 'lines.linewidth': 2, 'figure.dpi': 150})


def rd(n):
    p = IN / n
    return list(csv.DictReader(p.open())) if p.exists() else []


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ('pdf', 'png'):
        fig.savefig(FIG / f'{name}.{ext}', bbox_inches='tight')
    plt.close(fig)


def fig_h1():
    rows = [r for r in rd('H1_COMPARISONS.csv') if r['a_role'] == 'h1' and r['b_role'] == 'MZF' and r.get('ratio')]
    fig, ax = plt.subplots(figsize=(5.2, 2.8))
    for k, (blk, lab) in enumerate((('A_SF1', 'braço A (4.1.12)'), ('B_SF1', 'braço B (4.1.1)'))):
        rs = {r['mix']: r for r in rows if r['block'] == blk}
        xs = [i + (k - 0.5) * 0.18 for i, w in enumerate(MIXES) if w in rs]
        y = [float(rs[w]['ratio']) for w in MIXES if w in rs]
        lo = [float(rs[w]['ratio']) - float(rs[w]['boot_lo']) for w in MIXES if w in rs]
        hi = [float(rs[w]['boot_hi']) - float(rs[w]['ratio']) for w in MIXES if w in rs]
        ax.errorbar(xs, y, yerr=[lo, hi], fmt=MARK[k], color=PAL[k], ms=6, capsize=0, elinewidth=2, label=lab)
    ax.axhline(1.0, color=INK2, lw=1); ax.axhline(1.05, color=INK2, lw=1, ls=':')
    ax.text(4.45, 1.06, '1,05 (critério H1)', color=INK2, fontsize=7, ha='right', va='bottom')
    ax.set_xticks(range(5), MIXES); ax.set_ylabel('h1(Wi) / MZF(Wi)\n(métrica ponderada; IC 95% bootstrap)')
    ax.set_ylim(0, max(1.5, ax.get_ylim()[1])); ax.legend(loc='upper left', fontsize=8)
    save(fig, 'fig_h1_ratio')


def fig_protocol():
    rows = [r for r in rd('MZF_PROTOCOL_TOTALS.csv') if r['block'] == 'R_SF1' and 'FIRST' not in r['label']]
    if not rows:
        return
    import json
    ms = json.loads((HERE.parent / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
    role = {}
    for w in MIXES:
        role[(w, ms['h1'][f'SL_mix_{w}'])] = 'SchemaLens h1(Wi)'
        role[(w, f"MZF_{ms['MZF'][w]}")] = 'MZF(Wi)'
        role.setdefault((w, 'MZF_RRRR'), 'REF'); role.setdefault((w, 'MZF_DDDD'), 'DEN')
    series = ['SchemaLens h1(Wi)', 'MZF(Wi)', 'REF', 'DEN']
    fig, ax = plt.subplots(figsize=(5.6, 3.0))
    for k, s in enumerate(series):
        pts = [(MIXES.index(r['label']) + (k - 1.5) * 0.15, float(r['mean_total_s'])) for r in rows if role.get((r['label'], r['deployment'])) == s]
        if pts:
            ax.scatter([p[0] for p in pts], [max(p[1], 1e-2) for p in pts], marker=MARK[k], s=36, color=PAL[k], label=s, zorder=3,
                       edgecolors='white', linewidths=0.8)
    ax.set_yscale('log'); ax.set_xticks(range(5), MIXES); ax.set_ylabel('tempo de 100 operações (s, log)')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=4, fontsize=8)
    save(fig, 'fig_protocol_mozaffari_runtime')


def fig_robust():
    rows = [r for r in rd('MZF_PROTOCOL_TOTALS.csv') if r['block'] == 'ROB_SF1']
    if not rows:
        return
    import json
    ms = json.loads((HERE.parent / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
    names = {f"MZF_{ms['MZF'][w]}": f'MZF({w})' for w in MIXES}; names[ms['h1']['SL_unica']] = 'SL-única'
    order = [f"MZF_{ms['MZF'][w]}" for w in MIXES] + [ms['h1']['SL_unica']]
    fig, ax = plt.subplots(figsize=(5.8, 3.4))
    for k, d in enumerate(order):
        pts = sorted((int(r['label'][1:]), float(r['mean_total_s'])) for r in rows if r['deployment'] == d)
        ax.plot([p[0] for p in pts], [max(p[1], 1e-2) for p in pts], marker=MARK[k], ms=5, color=PAL[k], label=names[d])
    ax.set_yscale('log'); ax.set_xlabel('leituras na sequência (%)'); ax.set_ylabel('tempo de 100 operações (s, log)')
    ax.set_xticks(range(0, 101, 10)); ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=3, fontsize=8)
    save(fig, 'fig_robustness')


def fig_regret():
    rows = [r for r in rd('REGRET.csv') if r['block'] == 'A_SF1']
    if not rows:
        return
    import json
    ms = json.loads((HERE.parent / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
    fig, ax = plt.subplots(figsize=(5.2, 2.8))
    for k, (lab, f) in enumerate((('SchemaLens h1(Wi)', lambda w: ms['h1'][f'SL_mix_{w}']), ('MZF(Wi)', lambda w: f"MZF_{ms['MZF'][w]}"))):
        pts = []
        for i, w in enumerate(MIXES):
            r = next((r for r in rows if r['mix'] == w and r['deployment'] == f(w)), None)
            if r:
                pts.append((i + (k - 0.5) * 0.18, float(r['regret']) * 100))
        ax.scatter([p[0] for p in pts], [p[1] for p in pts], marker=MARK[k], s=40, color=PAL[k], label=lab, zorder=3)
    ax.set_xticks(range(5), MIXES); ax.set_ylabel('regret vs melhor medido (%)'); ax.axhline(5, color=INK2, lw=1, ls=':')
    ax.legend(loc='upper left', fontsize=8)
    save(fig, 'fig_regret')


if __name__ == '__main__':
    fig_h1(); fig_protocol(); fig_robust(); fig_regret()
    print(sorted(p.name for p in FIG.glob('*.png')))
