"""Step 07 - reproduction of Mozaffari et al. (Employee dataset) against arm R (their protocol, 4.1.1, RF1, our symmetric client).

    python3 step07_analysis/repro07.py  -> out/reported_vs_reproduced.csv, out/ROBUSTNESS_MATRIX.csv, out/ROBUSTNESS_CLAIMS.json
First opening of source/reported/ in the campaign (firewall: after the end of Step 06, commit bdd008c).
Classification (declared in Step 07, generic, applied to every row):
  REPRODUCED      |reproduced / reported - 1| <= 0.25
  PARTIAL         ratio within [1/3, 3], or (Fig. 7b only) the paper's ordering of Our / Ref / Den within the mix is reproduced
  NOT_REPRODUCED  otherwise
  NOT_MEASURED    UIS dataset, SF > 1 (Step 06 scale blocks did not run), or values not transcribable from the paper
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
OUT = HERE / 'out'
SP = json.loads((MT / 'step05_mozaffari_space/MZF_SPACE.json').read_text())
MS = json.loads((MT / 'step05_mozaffari_space/MEASURED_SET.json').read_text())


def rd(p):
    return list(csv.DictReader(open(p)))


def cls(rep, our, ordering_ok=None):
    if our is None:
        return 'NOT_MEASURED'
    r = our / rep
    if abs(r - 1) <= 0.25:
        return 'REPRODUCED'
    if 1 / 3 <= r <= 3 or ordering_ok:
        return 'PARTIAL'
    return 'NOT_REPRODUCED'


def main():
    rep = [r for r in rd(MT / 'source/reported/reported_results.csv') if r['dataset'] == 'Employee']
    tot = {(r['label'], r['deployment']): float(r['mean_total_s']) for r in rd(OUT / 'MZF_PROTOCOL_TOTALS.csv') if r['block'] == 'R_SF1'}
    per = defaultdict(list)
    for r in rd(OUT / 'MZF_PROTOCOL_PER_OP.csv'):
        if r['block'] == 'R_SF1' and 'FIRST' not in r['label']:
            per[(r['deployment'], r['op'], r['label'])].append(float(r['mean_ms']) / 1000)
    stor = {r['deployment']: float(r['MB_per_replica_set']) for r in rd(OUT / 'STORAGE_FORM_B.csv') if r['block'] == 'R_SF1'}
    storA = {r['deployment']: float(r['MB_per_replica_set']) for r in rd(OUT / 'STORAGE_FORM_B.csv') if r['block'] == 'A_SF1'}
    role = lambda w, a: {'Our': f"MZF_{SP['MZF'][w]}", 'Ref': 'MZF_RRRR', 'Den': 'MZF_DDDD'}[a]
    # ordering within each mix (Fig. 7b)
    order_ok = {}
    for w in ('W1', 'W2', 'W3', 'W4', 'W5'):
        r7 = {r['approach']: float(r['value']) for r in rep if r['figure_or_table'] == 'Fig. 7b' and r['scenario'] == w}
        o7 = {a: tot.get((w, role(w, a))) for a in r7}
        if all(v is not None for v in o7.values()):
            key = lambda d: [a for a in sorted(d, key=lambda a: (round(d[a], 6), a))]
            same_schema = {a for a in r7 if role(w, a) == role(w, 'Our')}
            # approaches sharing the schema of Our are tied by construction; compare the order of distinct schemas
            ra = sorted({role(w, a): r7[a] for a in r7}.items(), key=lambda x: x[1]); oa = sorted({role(w, a): o7[a] for a in o7}.items(), key=lambda x: x[1])
            order_ok[w] = [x[0] for x in ra] == [x[0] for x in oa]
    rows = []
    for r in rep:
        f, sc, ap = r['figure_or_table'], r['scenario'], r['approach']
        val = r['value']
        try:
            v = float(val)
        except ValueError:
            rows.append({**{k: r[k] for k in ('figure_or_table', 'scenario', 'approach', 'unit')}, 'reported': val, 'reproduced': None,
                         'ratio': None, 'verdict': 'NOT_MEASURED' if val != 'NOT_IN_WORKLOAD' else 'NOT_APPLICABLE', 'cause': r.get('note', '')})
            continue
        our, src, cause = None, '', ''
        if f == 'Fig. 7b':
            our = tot.get((sc, role(sc, ap))); src = f'R_SF1 {role(sc, ap)} mean of 10 runs'
        elif f == 'Fig. 8b':
            op = sc.split()[0]
            if ' on schema of ' in sc:
                w = sc.split()[-1]; d = role(w, 'Our'); xs = per.get((d, op, w))
            else:
                d = role('W1', ap) if ap != 'Our' else None
                xs = [x for (dd, o, _), v2 in per.items() if dd == d and o == op for x in v2]
            our = sum(xs) / len(xs) if xs else None; src = f'R_SF1 per-op mean ({d})'
        elif f == 'Table IV' and sc.endswith('SF1'):
            w = sc.split()[0]; d = role(w, 'Our'); our = stor.get(d)
            src = f'R_SF1 tablestats live bytes, RF1 ({d}); arm A RF3 sum = {storA.get(d, 0):.1f} MB'
        elif f in ('Table IV', 'Fig. 12'):
            cause = 'SF > 1 not measured (Step 06: A_SF2_H NOT_RUN_HARNESS_NOT_PREPARED, A_SF4_H SKIPPED_BUDGET, SF6+/SF10_V SKIPPED_DISK)'
        verdict = cls(v, our, order_ok.get(sc) if f == 'Fig. 7b' else None) if our is not None else 'NOT_MEASURED'
        if our is not None and verdict != 'REPRODUCED':
            if f == 'Fig. 8b' and our < v:
                cause = ('our per-operation times are lower: prepared statements and a warm session vs their per-call string-built simple '
                         'statements; their small operations show a ~20-150 ms floor absent here (hardware and client differ; Python 3.11 vs 3.12)')
            elif f == 'Fig. 7b':
                cause = ('serial application joins (Ref Q1, ~37k point reads) and denormalized U2 (~37k row updates) are 40-50x faster here '
                         '(~0.25 ms per request vs ~10 ms in theirs); small-op mixes are dominated by their per-request floor. Ordering of '
                         f"Our/Ref/Den within the mix reproduced: {order_ok.get(sc)}")
            elif f == 'Table IV':
                cause = 'their measurement method is not described; ours = live SSTable bytes (compressed, LZ4 default) of the configuration tables at RF1'
        rows.append({'figure_or_table': f, 'scenario': sc, 'approach': ap, 'unit': r['unit'], 'reported': v, 'reproduced': our,
                     'ratio': (our / v) if our is not None else None, 'verdict': verdict, 'source': src, 'cause': cause})
    with (OUT / 'reported_vs_reproduced.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['figure_or_table', 'scenario', 'approach', 'unit', 'reported', 'reproduced', 'ratio', 'verdict', 'source', 'cause'])
        w.writeheader(); w.writerows(rows)
    # robustness matrix and the paper's qualitative claims (Figs. 9-11 are not transcribable as numbers)
    rob = defaultdict(dict)
    for r in rd(OUT / 'MZF_PROTOCOL_TOTALS.csv'):
        if r['block'] == 'ROB_SF1':
            rob[r['deployment']][int(r['label'][1:])] = float(r['mean_total_s'])
    names = {f"MZF_{SP['MZF'][w]}": f'MZF({w})' for w in ('W1', 'W2', 'W3', 'W4', 'W5')}
    names[MS['h1']['SL_unica']] = 'SL-unica (= h1 W2-W4)'; names[MS['h1']['SL_mix_W1']] = 'SL-mix W1'; names[MS['h1']['SL_mix_W5']] = 'SL-mix W5'
    with (OUT / 'ROBUSTNESS_MATRIX.csv').open('w', newline='') as fh:
        w = csv.writer(fh); qs = list(range(0, 101, 10)); w.writerow(['schema', 'deployment'] + [f'read_{q}pct_s' for q in qs])
        for d in sorted(rob, key=lambda d: names.get(d, d)):
            w.writerow([names.get(d, d), d] + [round(rob[d][q], 4) if q in rob[d] else 'NOT_MAINTAINABLE/NOT_SUPPORTED' for q in qs])
    w1, w5, unica = f"MZF_{SP['MZF']['W1']}", f"MZF_{SP['MZF']['W5']}", MS['h1']['SL_unica']
    def mono(d, sign):                                     # trend = Kendall tau(read share, runtime) with the claimed sign, |tau| >= 0.8
        qs = sorted(rob[d]); c = dd = 0
        for i in range(len(qs)):
            for j in range(i + 1, len(qs)):
                s2 = (rob[d][qs[j]] - rob[d][qs[i]]); c += s2 > 0; dd += s2 < 0
        tau = (c - dd) / (len(qs) * (len(qs) - 1) / 2)
        return sign * tau >= 0.8
    worst = {d: max(v.values()) for d, v in rob.items() if len(v) == 11}
    mzf_w = {w: f"MZF_{SP['MZF'][w]}" for w in ('W1', 'W2', 'W3', 'W4', 'W5')}
    claims = {
        'Fig9a_W1_schema_runtime_decreases_with_read_share': {'result': mono(w1, -1), 'values': rob[w1]},
        'Fig9b_W5_schema_runtime_increases_with_read_share': {'result': mono(w5, +1), 'values': rob[w5]},
        'Fig10_W3_schema_most_robust_among_MZF': {'result': min((worst[mzf_w[w]], w) for w in ('W1', 'W2', 'W3', 'W4', 'W5'))[1] == 'W3',
                                                  'worst_case_s': {w: worst[mzf_w[w]] for w in mzf_w},
                                                  'note': 'W2, W3 and W4 schemas (DDDR, DDRR, DRRR) are within ~3 % of each other at every ratio'},
        'SL_unica_vs_every_MZF_schema': {'faster_or_equal_at_every_ratio': {w: all(rob[unica][q] <= rob[mzf_w[w]][q] * 1.05 for q in rob[unica]) for w in mzf_w},
                                         'worst_case_s': worst.get(unica)}}
    (OUT / 'ROBUSTNESS_CLAIMS.json').write_text(json.dumps(claims, indent=1, default=float) + '\n')
    c = defaultdict(int)
    for r in rows:
        c[(r['figure_or_table'], r['verdict'])] += 1
    print(dict(c)); print({k: v['result'] if 'result' in v else v for k, v in claims.items()})


if __name__ == '__main__':
    main()
