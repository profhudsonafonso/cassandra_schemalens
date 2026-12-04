"""Step 03 (GATE 03) - CCR and VSF per mix (SchemaLens article Eq. 23, Section 4.9: VSF = sum_{c in C} |cover(c)| / |C|).

    python vsf03.py -> VSF_CCR_BY_MIX.csv
Per mix m the space is generated with the unmodified V9 stages restricted to that mix (WORKLOADS = (m,)): P_m, C_m, CCR_m = 1 - |C_m|/|P_m|.
cover_m(c) (validated coverage, as phase2_stages.e13): reads q with a route from routes.read_options whose MAIN table is c and whose tables
(main and lookups) are all maintainable for every write active in m (routes.write_needs). Secondary variant: main OR lookup.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import sl9_adapter as A

HERE = Path(__file__).resolve().parent


def main():
    F, R, S = A.load_v9()
    mixes = json.loads((A.MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes']
    rows = []
    for m in A.MIXES:
        F.WORKLOADS = (m,)
        ev, act, P, C, fus = S.generate()
        active_w = [w for w in A.WRITE_IDS if mixes[m]['f_m_normalised'][A.OPS[w]] > 0]
        ok_table = {t['canonical_id']: all(R.write_needs(w, t).get('maintainable', True) for w in active_w) for t in C}
        cover = {t['canonical_id']: set() for t in C}; cover2 = {t['canonical_id']: set() for t in C}
        for q in A.READ_IDS:
            for o in R.read_options(q, C):
                tabs = [o['main']] + [lk[3] for lk in o['lookups']]
                if all(ok_table[x] for x in tabs):
                    cover[o['main']].add(A.OPS[q])
                    for x in tabs:
                        cover2[x].add(A.OPS[q])
        nm = {t['canonical_id']: t['name'] for t in C}
        rows.append({'mix': m, 'P_size': len(P), 'C_size': len(C), 'CCR': 1 - len(C) / len(P),
                     'VSF': sum(len(v) for v in cover.values()) / len(C), 'VSF_main_or_lookup': sum(len(v) for v in cover2.values()) / len(C),
                     'tables_with_empty_cover': ';'.join(nm[k] for k, v in cover.items() if not v),
                     'unmaintainable_in_mix': ';'.join(nm[k] for k, v in ok_table.items() if not v),
                     'cover': json.dumps({nm[k]: sorted(v) for k, v in cover.items()}),
                     'note': 'canonical ids are renumbered per mix; tables are identified by name (physical-id suffix)'})
    F.WORKLOADS = A.MIXES
    with (HERE / 'VSF_CCR_BY_MIX.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(r['mix'], '|P|', r['P_size'], '|C|', r['C_size'], 'CCR %.4f' % r['CCR'], 'VSF %.4f' % r['VSF'], '(main|lookup %.4f)' % r['VSF_main_or_lookup'],
              'empty', r['tables_with_empty_cover'], 'unmaintainable', r['unmaintainable_in_mix'])


if __name__ == '__main__':
    main()
