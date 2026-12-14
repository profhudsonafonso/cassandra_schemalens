#!/usr/bin/env python3
"""FASE D2 — calibração descritiva R5 da máquina D (TPCX-DL-1.0, protocolo congelado) contra:
  (a) máquina A, Step 7 (protocolo original, cápsula) — mesma construção de harness/tpcx_dl/calibrate_r5.py;
  (b) máquina B, TPCX-DL-1.0 S0/S1 (results_machine_B do pacote) — mesmo protocolo, comparação direta entre réplicas.
Reutiliza as funções do calibrate_r5.py congelado (sem modificá-lo); só os rótulos de máquina são os da D.
Também recalcula a duração do S3 com os custos medidos em D (função project() congelada) para a regra P3 (> 120 h).

    python -B calibrate_D.py RUNS_D RUNS_B CAPSULE_RESULTS_STEP07 OUT_DIR
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HARNESS = Path(__file__).resolve().parents[1] / 'harness' / 'tpcx_dl'
sys.path.insert(0, str(HARNESS))
import calibrate_r5 as C  # noqa: E402  (frozen file, functions only)
import dl_core as D  # noqa: E402

CAND, AA = C.CAND, C.AA


def ev_by_variant(st):
    ev = {}
    for r in st['runs'].values():
        if r.get('status') == 'DONE' and r['window_guard']['passed']:
            ev.setdefault(r['variant'], []).append(r['events_per_second'])
    return {v: float(np.mean(x)) for v, x in ev.items()}


def machine_metrics(run_dir):
    rows, st = C.load_b(run_dir)
    m, by = C.per_variant_b(rows)
    fl, flper = C.floor_b(by)
    order, score = C.rank_r4(m)
    cml = {v: m[v]['CML_ms'] for v in m}
    return {'m': m, 'floor': fl, 'floor_pairs': flper, 'order': order, 'score': score, 'cml': cml,
            'tie': C.tie_set(cml, fl, order), 'ev': ev_by_variant(st), 'rows': rows}


def inversions(ref, ref_floor, x, x_floor):
    inv = []
    for i, a in enumerate(CAND):
        for b in CAND[i + 1:]:
            r_says, x_says = ref[a] < ref[b], x[a] < x[b]
            gr, gx = abs(ref[a] / ref[b] - 1) * 100, abs(x[a] / x[b] - 1) * 100
            if r_says != x_says and gr > ref_floor and gx > x_floor:
                inv.append({'pair': [a, b], 'gap_ref_pct': gr, 'gap_D_pct': gx})
    return inv


def status_counts(rows):
    c = {}
    for r in rows:
        c[r['status']] = c.get(r['status'], 0) + 1
    return c


def main():
    runs_d, runs_b, cap, out = map(Path, sys.argv[1:5]); out.mkdir(parents=True, exist_ok=True)
    res, table = {}, []
    for sc in ('S0', 'S1'):
        d = machine_metrics(runs_d / f'{sc}_campaign')
        b = machine_metrics(runs_b / f'{sc}_campaign')
        mean_a, floor_a, thr_a = C.load_a(cap, sc)
        order_a = sorted(CAND, key=lambda v: mean_a[v])
        inv_a = inversions(mean_a, floor_a, d['cml'], d['floor'])
        inv_b = inversions(b['cml'], b['floor'], d['cml'], d['floor'])
        res[sc] = {
            'scale': sc, 'protocol_version': D.PROTOCOL_VERSION, 'machine_id': 'D', 'deviation_ids': D.DEVIATION_IDS,
            'ranking_D_R4': d['order'], 'ranking_B_R4': b['order'], 'ranking_A_step07_mean': order_a,
            'kendall_tau_b_D_vs_A': C.kendall_tau_b({v: d['score'][v] for v in CAND}, {v: mean_a[v] for v in CAND}),
            'kendall_tau_b_D_vs_B': C.kendall_tau_b({v: d['score'][v] for v in CAND}, {v: b['score'][v] for v in CAND}),
            'floor_D_pct': d['floor'], 'floor_D_pairs_pct': d['floor_pairs'], 'floor_B_pct': b['floor'], 'floor_A_pct': floor_a,
            'tie_set_D': d['tie'], 'tie_set_B': b['tie'], 'tie_set_A': C.tie_set(mean_a, floor_a, order_a),
            'status_counts_D': status_counts(d['rows']), 'status_counts_B': status_counts(b['rows']),
            'inversions_beyond_floor_vs_A': inv_a, 'inversions_beyond_floor_vs_B': inv_b,
            'R5_outcome': 'DESCRIPTIVE_CONTINUE' if not (inv_a or inv_b) else
                          'INVERSION_BEYOND_FLOOR -> check parity report (P1 only with a config difference)',
            'per_variant': {}}
        for v in sorted(d['m']):
            x, y = d['m'][v], b['m'].get(v, {})
            pv = {'D_QCR_pct': x['QCR_pct'], 'D_TR_pct': x['TR_pct'], 'D_CML_ms': x['CML_ms'], 'D_p50_capped_ms': x.get('p50_capped_ms'),
                  'D_p95_capped_ms': x['p95_capped_ms'], 'D_p99_capped_ms': x['p99_capped_ms'],
                  'B_QCR_pct': y.get('QCR_pct'), 'B_CML_ms': y.get('CML_ms'), 'A_mean_ms': mean_a.get(v),
                  'ratio_D_over_B': x['CML_ms'] / y['CML_ms'] if y else None,
                  'ratio_D_over_A': x['CML_ms'] / mean_a[v] if v in mean_a else None,
                  'D_ingest_ev_s': d['ev'].get(v), 'B_ingest_ev_s': b['ev'].get(v), 'A_ingest_ev_s': thr_a.get(v),
                  'ingest_ratio_D_over_B': d['ev'][v] / b['ev'][v] if v in d['ev'] and v in b['ev'] else None}
            res[sc]['per_variant'][v] = pv
            table.append({'protocol_version': D.PROTOCOL_VERSION, 'machine_id': 'D', 'deviation_ids': D.DEVIATION_IDS, 'scale': sc, 'variant': v, **pv})
    proj = C.project(runs_d)
    freeze = json.loads((Path(__file__).resolve().parents[1] / 'PROTOCOL_TPCX_DL_FREEZE.json').read_text())
    reps = freeze['repetitions']
    s3 = proj['S3'][f'{reps}_reps_hours']
    decision = {'repetitions_from_freeze': reps, 'S3_hours_projected_D': s3, 'S3_hours_projected_B_freeze': freeze['R3']['S3_hours_projected'],
                'P3_ceiling_h': C.P3_CEILING_H, 'P3_stop': s3 > C.P3_CEILING_H,
                'note': 'projection = frozen calibrate_r5.project() on machine D measured S0/S1 phase costs; excludes correctness run and analysis'}
    (out / 'CALIBRATION_R5_D.json').write_text(json.dumps(res, indent=1, default=float))
    (out / 'S3_DURATION_D.json').write_text(json.dumps({'projection': proj, 'decision': decision}, indent=1, default=float))
    with (out / 'CALIBRATION_R5_D_TABLE.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(table[0])); w.writeheader(); w.writerows(table)
    for sc, c in res.items():
        print(sc, 'D', c['ranking_D_R4'], 'B', c['ranking_B_R4'], 'A', c['ranking_A_step07_mean'],
              'tauDA', round(c['kendall_tau_b_D_vs_A'], 3), 'tauDB', round(c['kendall_tau_b_D_vs_B'], 3),
              'tieD', c['tie_set_D'], 'tieB', c['tie_set_B'], 'floorD', round(c['floor_D_pct'], 2), c['R5_outcome'], c['status_counts_D'])
        for v, x in c['per_variant'].items():
            print('   ', v, 'CML_D', round(x['D_CML_ms'], 2), 'D/B', x['ratio_D_over_B'] and round(x['ratio_D_over_B'], 3),
                  'D/A', x['ratio_D_over_A'] and round(x['ratio_D_over_A'], 3), 'ev/s D/B', x['ingest_ratio_D_over_B'] and round(x['ingest_ratio_D_over_B'], 3))
    print('DECISION', json.dumps(decision, default=float))


if __name__ == '__main__':
    main()
