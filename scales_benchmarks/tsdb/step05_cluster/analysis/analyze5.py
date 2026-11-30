"""Step 5E analysis: S0 RF3 (3 nodes, single host) vs Step 4 S0 RF1. Retrospective only (scientific firewall):
nothing here feeds back into activation, specifications, plans, Stage 7/8 or the HBench.

    python analyze5.py
Reuses the Step 4 analysis functions (same bootstrap, B, seed, noise floor, method_eval) pointed at the Step 5 runs.
Writes ONLY under step05_cluster/analysis/:
  PERFORMANCE_SUMMARY_RF3.csv, METHOD_METRICS_RF3.json, RF1_RF3_COMPARISON.csv, RANK_CHANGES.csv, PRESERVATION_METRICS.json,
  IOT_CLASS_WEIGHTING_RF3.csv, STORAGE_PER_NODE.csv, STORAGE_AGGREGATE.csv, RF3_SCALE_STORAGE_PROJECTION.csv,
  RF3_CAPACITY_SUMMARY_PT.md, TELEMETRY_SUMMARY.csv, ANALYSIS.json
Comparisons RF1 vs RF3 are cross-campaign (different executions, days and deployments): NOT paired; ratios are of point
estimates and their CIs are reported side by side. Topology and replication effects are confounded (3-node RF3 vs 1-node RF1).
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STEP5 = HERE.parent
REPO = STEP5.parents[2]
STEP4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
sys.path.insert(0, str(STEP4))
_s = importlib.util.spec_from_file_location('a4', STEP4 / 'analysis/analyze.py')
A = importlib.util.module_from_spec(_s); _s.loader.exec_module(A)
C, ME, S = A.C, A.ME, A.S
NODES = [n['name'] for n in json.loads((STEP5 / 'config/cluster_config.json').read_text())['nodes']]
GiB = 1024 ** 3
COMMITLOG_PEAK = 8 * GiB
COMPACTION_HEADROOM = 1.0


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def jl(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()] if Path(p).exists() else []


def storage_iot5():
    """Step 4 storage_iot with the Step 5 keyspace prefix (sl_s5_iot_); live/total bytes are summed over the 3 replicas."""
    run = STEP5 / 'benchmark/iot/run1'
    st = defaultdict(lambda: {'live_bytes': 0, 'total_bytes': 0, 'tables': 0, 'partitions': 0, 'sstables': 0})
    for r in A.rcsv(run / 'storage_tables.csv'):
        s = st[r['keyspace']]; s['live_bytes'] += int(r['space_used_live_bytes']); s['total_bytes'] += int(r['space_used_total_bytes'])
        s['tables'] += 1; s['partitions'] += int(r['number_of_partitions']); s['sstables'] += int(r['sstable_count'])
    phys = A.physical(run / 'physical_storage.jsonl')[0]
    out = {}
    for v in C.read(run / 'manifest.json')['variants']:
        ks = 'sl_s5_iot_' + v['ks']
        out[v['label']] = {**st[ks], 'keyspace': ks, 'physical_bytes': phys['keyspaces'].get(ks), 'commitlog_bytes': phys['commitlog_bytes']}
    return out


def rf3_runs():
    A.STEP = STEP5
    A.storage_iot = storage_iot5
    pi, cw, mi, si = A.iot(); pt, mt, st = A.tpcx(); ps, ms, ss = A.tsbs()
    for p in pi + pt + ps:
        p['dataset'] = p['dataset'] + ' RF3'
    for m in (mi, mt, ms['natural'], ms['aligned']):
        m['universe'] = m['universe'].replace('RF1', 'RF3 3-node single host')
    return pi, cw, mi, si, pt, mt, st, ps, ms, ss


# ------------------------------------------------------------------------------------------------ RF1 vs RF3
METRIC = {'iot': 'decision_metric_uniform_class_mean_ms', 'tpcx': 'decision_metric_read_mean_ms', 'tsbs': 'natural_mix_mean_ms'}


def compare(perf3):
    perf1 = A.rcsv(STEP4 / 'analysis/PERFORMANCE_SUMMARY.csv')
    p1 = {(r['benchmark'], r['variant']): r for r in perf1}
    rows = []
    for r3 in perf3:
        b, v = r3['benchmark'], r3['variant']; r1 = p1.get((b, v))
        if not r1:
            continue
        cols = [METRIC[b], 'p50_ms', 'p95_ms', 'p99_ms'] if b != 'tsbs' else \
            ['natural_mix_mean_ms', 'natural_p50_ms', 'natural_p95_ms', 'natural_p99_ms', 'aligned_mix_mean_ms', 'aligned_p95_ms']
        row = {'benchmark': b, 'variant': v}
        for c in cols:
            a1, a3 = float(r1[c]), float(r3[c]); row[f'rf1_{c}'] = a1; row[f'rf3_{c}'] = a3; row[f'ratio_rf3_over_rf1_{c}'] = a3 / a1
        lo = 'ci_lo' if b != 'tsbs' else 'natural_ci_lo'; hi = 'ci_hi' if b != 'tsbs' else 'natural_ci_hi'
        row.update({'rf1_ci': f"[{float(r1[lo]):.4f}, {float(r1[hi]):.4f}]", 'rf3_ci': f"[{float(r3[lo]):.4f}, {float(r3[hi]):.4f}]",
                    'cis_overlap': not (float(r3[lo]) > float(r1[hi]) or float(r1[lo]) > float(r3[hi]))})
        if b == 'tpcx':
            row.update({'rf1_ingest_events_per_s': float(r1['ingest_events_per_second_mean']), 'rf3_ingest_events_per_s': r3['ingest_events_per_second_mean'],
                        'ratio_ingest_throughput_rf3_over_rf1': r3['ingest_events_per_second_mean'] / float(r1['ingest_events_per_second_mean'])})
        if b == 'tsbs':
            row.update({'rf1_load_seconds': float(r1['load_seconds']), 'rf3_load_seconds': r3['load_seconds'],
                        'ratio_load_time_rf3_over_rf1': r3['load_seconds'] / float(r1['load_seconds'])})
        row['comparison_type'] = 'CROSS_CAMPAIGN_NOT_PAIRED (topology + replication confounded)'
        rows.append(row)
    return rows


def ranks(perf, b, metric, labels):
    xs = sorted(labels, key=lambda v: perf[v][metric])
    return {v: i + 1 for i, v in enumerate(xs)}


def rank_changes(perf3, m1, m3):
    perf1 = {(r['benchmark'], r['variant']): r for r in A.rcsv(STEP4 / 'analysis/PERFORMANCE_SUMMARY.csv')}
    perf3d = {(r['benchmark'], r['variant']): r for r in perf3}
    rows, taus = [], {}
    for b, key in (('iot', 'iot'), ('tpcx', 'tpcx'), ('tsbs', 'tsbs_natural'), ('tsbs', 'tsbs_aligned')):
        metric = METRIC[b] if key != 'tsbs_aligned' else 'aligned_mix_mean_ms'
        uni = m3[key]['tied_with_best'] and None
        space = sorted(set(m3[key].get('space_labels') or []))
        labels = space
        r1 = {v: float(perf1[(b, v)][metric]) for v in labels}; r3 = {v: float(perf3d[(b, v)][metric]) for v in labels}
        k1 = {v: i + 1 for i, v in enumerate(sorted(labels, key=r1.get))}; k3 = {v: i + 1 for i, v in enumerate(sorted(labels, key=r3.get))}
        for v in labels:
            rows.append({'benchmark': key, 'deployment': v, 'rf1_mean_ms': r1[v], 'rf3_mean_ms': r3[v], 'rf1_rank': k1[v], 'rf3_rank': k3[v],
                         'rank_change': k3[v] - k1[v], 'in_hbench_v3': v in (m3[key].get('hbench_labels') or []),
                         'rf1_tied_with_best': v in m1[key]['tied_with_best'], 'rf3_tied_with_best': v in m3[key]['tied_with_best']})
        taus[key] = ME.kendall_tau([r1[v] for v in labels], [r3[v] for v in labels])
    return rows, taus


def preservation(m1, m3, taus):
    keys = ['measured_best', 'measured_best_read_ms', 'top1_strict', 'top1_within_noise', 'top3', 'near_best_5pct', 'regret',
            'pareto_retention', 'reduction', 'kendall_tau_score_vs_read', 'noise_floor_pct', 'tied_with_best', 'measured_pareto']
    out = {}
    for k in ('iot', 'tpcx', 'tsbs_natural', 'tsbs_aligned'):
        a, b = m1[k], m3[k]
        out[k] = {'rf1': {x: a.get(x) for x in keys}, 'rf3': {x: b.get(x) for x in keys},
                  'best_identity_preserved': a['measured_best'] == b['measured_best'],
                  'rf3_best_was_tied_with_best_in_rf1': b['measured_best'] in a['tied_with_best'],
                  'rf1_best_tied_with_best_in_rf3': a['measured_best'] in b['tied_with_best'],
                  'pareto_set_jaccard': len(set(a['measured_pareto']) & set(b['measured_pareto'])) / len(set(a['measured_pareto']) | set(b['measured_pareto'])),
                  'kendall_tau_rf1_vs_rf3_decision_metric': taus[k],
                  'hbench_top1_status_rf1': 'strict' if a['top1_strict'] else ('within_noise' if a['top1_within_noise'] else 'no'),
                  'hbench_top1_status_rf3': 'strict' if b['top1_strict'] else ('within_noise' if b['top1_within_noise'] else 'no'),
                  'decision_stability': 'HBench top-1 decision unchanged' if (a['top1_strict'] or a['top1_within_noise']) == (b['top1_strict'] or b['top1_within_noise'])
                  else 'HBench top-1 decision changed'}
    return out


def m4():
    d = json.loads((STEP4 / 'analysis/METHOD_METRICS.json').read_text())
    return {'iot': d['iot'], 'tpcx': d['tpcx'], 'tsbs_natural': d['tsbs']['natural'], 'tsbs_aligned': d['tsbs']['aligned']}


def space_info(m, perf, b, hb_labels):
    m['space_labels'] = [p['variant'] for p in perf if p['benchmark'] == b and (p['variant'].startswith('H_') or p['variant'].startswith('h_')
                         or p['variant'].startswith('TS')) and not p['variant'].lower().endswith('_aa')]
    m['hbench_labels'] = hb_labels
    return m


# ------------------------------------------------------------------------------------------------ storage
def per_node_rows():
    """Per-node physical bytes (du) of every benchmark keyspace, from the Step 5 physical_storage logs."""
    rows = []
    srcs = {'iot': STEP5 / 'benchmark/iot/run1/physical_storage.jsonl', 'tpcx': STEP5 / 'benchmark/tpcx/run1_storage/physical_storage.jsonl',
            'tsbs': STEP5 / 'benchmark/tsbs/nested_run1_storage/physical_storage.jsonl'}
    for b, p in srcs.items():
        recs = jl(p)
        if b != 'tpcx':
            recs = recs[:1]                                     # first capture = after load + flush (same phase as Step 4)
        seen = set()
        for rec in recs:
            for n, pn in rec.get('per_node', {}).items():
                for ks, by in pn['keyspaces'].items():
                    if (n, ks) in seen:
                        continue
                    seen.add((n, ks))
                    rows.append({'benchmark': b, 'node': n, 'keyspace': ks, 'physical_bytes': by, 'node_commitlog_bytes': pn['commitlog_bytes'],
                                 'node_data_dir_total_bytes': pn['data_dir_total_bytes'], 'phase': 'after load + flush + compaction wait'})
    return rows


def aggregate_rows(si, st, ss, pn):
    s4 = {(r['benchmark'], r['deployment']): r for r in A.rcsv(STEP4 / 'analysis/S0_MEASURED_STORAGE.csv')}
    pern = defaultdict(dict)
    for r in pn:
        pern[(r['benchmark'], r['keyspace'])][r['node']] = r['physical_bytes']
    rows = []
    for b, sto in (('iot', si), ('tpcx', st), ('tsbs', ss)):
        for v, s in sto.items():
            phys3 = s.get('physical_bytes', s.get('physical_bytes_after_ingestion_mean'))
            live3 = s.get('live_bytes', s.get('live_bytes_after_ingestion_mean'))
            r1 = s4.get((b, v)) or {}
            phys1 = float(r1['measured_s0_physical_bytes']) if r1.get('measured_s0_physical_bytes') else None
            live1 = float(r1['measured_s0_live_bytes']) if r1.get('measured_s0_live_bytes') else None
            if b == 'tpcx':                                     # one keyspace per valid run: per-node mean over those runs
                kss = [r['keyspace'] for r in C.read(STEP5 / 'benchmark/tpcx/run1/manifest.json')['runs']
                       if r['variant'] == v and r['isolation_guard']['passed']]
                per = [pern.get((b, k), {}) for k in kss]
                nodes = {n: float(np.mean([x[n] for x in per if x.get(n)])) for n in NODES if any(x.get(n) for x in per)}
            else:
                nodes = pern.get((b, s.get('keyspace')), {})
            rows.append({'benchmark': b, 'deployment': v, 'rf1_physical_bytes_step4': phys1, 'rf3_aggregate_physical_bytes': phys3,
                         'rf3_per_node_physical_bytes': json.dumps(nodes) if nodes else None,
                         'rf3_per_node_min': min(nodes.values()) if nodes else None, 'rf3_per_node_max': max(nodes.values()) if nodes else None,
                         'storage_ratio_rf3_aggregate_over_rf1': phys3 / phys1 if phys1 and phys3 else None,
                         'per_node_over_rf1': (phys3 / 3) / phys1 if phys1 and phys3 else None,
                         'rf1_live_bytes_step4': live1, 'rf3_aggregate_live_bytes': live3,
                         'live_ratio_rf3_over_rf1': live3 / live1 if live1 and live3 else None,
                         'phase': 'TPCx: mean over valid runs after full ingestion; IoT/TSBS: after load+flush' ,
                         'note': 'du includes per-SSTable component files; per-node replicas compact independently'})
    return rows


def disk_now():
    st = os.statvfs(str(REPO)); total = st.f_blocks * st.f_frsize; free = st.f_bavail * st.f_frsize
    return total, free, max(20 * GiB, int(0.2 * total))


def projection(agg, st):
    total, free, res = disk_now()
    rows = []
    for b in ('iot', 'tpcx', 'tsbs'):
        ag = [r for r in agg if r['benchmark'] == b and r['rf3_aggregate_physical_bytes']]
        if b == 'tpcx':
            uni = sum(r['rf3_aggregate_physical_bytes'] * st[r['deployment']]['keyspaces_in_campaign'] for r in ag)
        else:
            uni = sum(r['rf3_aggregate_physical_bytes'] for r in ag)
        largest = max(r['rf3_aggregate_physical_bytes'] for r in ag)
        ratio = float(np.median([r['storage_ratio_rf3_aggregate_over_rf1'] for r in ag if r['storage_ratio_rf3_aggregate_over_rf1']]))
        for sid, k in [('S0', 1)] + list(A.SCALE[b].items()):
            steady = uni * k
            peak = int(steady + COMPACTION_HEADROOM * largest * k + 3 * COMMITLOG_PEAK + 0.02 * steady)
            need = max(0, peak + res - free)
            rows.append({'benchmark': b, 'scale': sid, 'factor_vs_S0': k, 'measured_s0_rf3_universe_aggregate_bytes': uni,
                         'median_measured_ratio_rf3_over_rf1': ratio,
                         'rf3_steady_aggregate_bytes': int(steady), 'rf3_steady_per_node_bytes': int(steady / 3),
                         'rf3_single_host_peak_bytes': peak, 'available_disk_bytes': free, 'reserve_bytes': res,
                         'usable_above_reserve_bytes': free - res, 'required_additional_bytes': need,
                         'verdict': 'MEASURED' if sid == 'S0' else ('SAFE_SINGLE_HOST' if need == 0 else 'INSUFFICIENT_SINGLE_HOST'),
                         'basis': 'S0 RF3 aggregate physical bytes MEASURED on the cluster x logical scale factor; peak adds compaction headroom '
                                  '(largest keyspace, all 3 replicas compacting together), 3 commitlogs of 8 GiB and ~2% outputs',
                         'label': 'MEASURED' if sid == 'S0' else 'EXTRAPOLATION_FROM_MEASURED_S0_RF3'})
    return rows, (total, free, res)


def gb(x):
    return f'{x / 1e9:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.') + ' GB'


def capacity_md(proj, disk, agg):
    total, free, res = disk
    L = ['# Resumo de capacidade RF3 — Step 5 (armazenamento RF3 medido em S0)', '',
         '> S0 RF3 é **medido** no cluster de 3 nós (du por nó, somado sobre as réplicas). S1–S3 são **extrapolações lineares** '
         'a partir dessa medição; não são medições.', '',
         f'Disco (capacidade física única, `/dev/nvme0n1p2`: dados, Docker, os 3 volumes e commitlogs): {gb(total)} totais, '
         f'{gb(free)} livres agora; reserva = max(20 GiB, 20%) = {gb(res)}; utilizável acima da reserva = {gb(free - res)}.', '',
         '| benchmark | escala | fator | RF3 estável agregado | RF3 por nó | pico RF3 num único host | falta | veredito |', '|---|---|---|---|---|---|---|---|']
    for r in proj:
        L.append(f"| {r['benchmark']} | {r['scale']} | {r['factor_vs_S0']} | {gb(r['rf3_steady_aggregate_bytes'])} | {gb(r['rf3_steady_per_node_bytes'])} | "
                 f"{gb(r['rf3_single_host_peak_bytes'])} | {gb(r['required_additional_bytes'])} | {r['verdict']} |")
    for sid in ('S1', 'S2', 'S3'):
        tot = sum(r['rf3_single_host_peak_bytes'] for r in proj if r['scale'] == sid)
        L.append(f"\nTodos os três benchmarks em {sid} carregados ao mesmo tempo (pior caso): {gb(tot)} — "
                 f"{'cabe' if tot <= free - res else 'NÃO cabe'} acima da reserva.")
    ratios = [r['storage_ratio_rf3_aggregate_over_rf1'] for r in agg if r['storage_ratio_rf3_aggregate_over_rf1']]
    L += ['', f'Razão medida RF3 agregado / RF1 (Step 4), por deployment: mediana {np.median(ratios):.3f}, '
          f'min {min(ratios):.3f}, max {max(ratios):.3f} (esperado ≈ 3 por replicação; desvios vêm de compactação independente por nó e do '
          'overhead fixo de componentes de SSTable em keyspaces pequenos).', '',
          '**Único host × hosts independentes.** Aqui os 3 nós dividem o mesmo SSD, então o requisito é o pico agregado. '
          'Em 3 hosts físicos, cada um precisaria apenas da coluna "RF3 por nó" mais sua folga de compactação, commitlog e reserva.', '',
          'Recomendação operacional: executar um benchmark por vez e uma escala por vez; repetir o preflight de disco antes de cada '
          'deployment e repetição (já implementado); não apagar dados históricos para abrir espaço.']
    (HERE / 'RF3_CAPACITY_SUMMARY_PT.md').write_text('\n'.join(L) + '\n')


def telemetry_summary():
    rows = []
    for name, p in (('iot', STEP5 / 'benchmark/iot/run1_telemetry.csv'), ('tpcx', STEP5 / 'benchmark/tpcx/run1_telemetry.csv'),
                    ('tsbs', STEP5 / 'benchmark/tsbs/nested_run1_telemetry.csv')):
        if not p.exists():
            continue
        data = A.rcsv(p)
        for n in NODES:
            d = [r for r in data if r['node_id'] == n]
            cpu = [float(r['cpu_pct'].rstrip('%')) for r in d if r['cpu_pct'] not in ('', None, '--')]
            heap = [float(r['heap_used_mb']) for r in d if r['heap_used_mb']]
            drop = [int(r['dropped_messages_total']) for r in d if r['dropped_messages_total']]
            comp = [int(r['active_or_pending_compactions']) for r in d if r['active_or_pending_compactions'] not in ('', None)]
            rows.append({'benchmark': name, 'node': n, 'samples': len(d), 'cpu_pct_mean': float(np.mean(cpu)) if cpu else None,
                         'cpu_pct_max': max(cpu) if cpu else None, 'heap_used_mb_max': max(heap) if heap else None,
                         'dropped_messages_max_cumulative': max(drop) if drop else None,
                         'samples_with_compaction_activity': sum(1 for c in comp if c > 0),
                         'min_host_disk_free_bytes': min(int(r['host_disk_free_bytes']) for r in d) if d else None})
        ov = Path(str(p) + '.overhead.json')
        if ov.exists():
            o = json.loads(ov.read_text()); rows.append({'benchmark': name, 'node': 'MONITOR_OVERHEAD', 'samples': o['samples'],
                                                          'cpu_pct_mean': None, 'note': json.dumps(o)})
    return rows


def main():
    m1 = m4()
    pi, cw, mi, si, pt, mt, st, ps, ms, ss = rf3_runs()
    perf3 = pi + pt + ps
    wcsv('PERFORMANCE_SUMMARY_RF3.csv', perf3); wcsv('IOT_CLASS_WEIGHTING_RF3.csv', cw)
    m3 = {'iot': mi, 'tpcx': mt, 'tsbs_natural': ms['natural'], 'tsbs_aligned': ms['aligned']}
    hb_iot = [p['variant'] for p in pi if p['variant'] in (mi.get('hbench_labels') or [])]
    reg_iot = C.read(STEP5 / 'benchmark/iot/run1/manifest.json')['variants']
    space_info(mi, pi, 'iot', [v['label'] for v in reg_iot if v.get('in_hbench_v3')])
    mi['space_labels'] = [v['label'] for v in reg_iot if v['kind'] == 'cover']
    tpcx_reg = C.read(STEP5 / 'benchmark/tpcx/run1_HARNESS_REGISTRATION.json')
    mt['space_labels'] = [v['label'] for v in tpcx_reg['variants'] if v['kind'] == 'cover']
    mt['hbench_labels'] = C.read(REPO / 'tpcx_iot/v3_unified/PREREGISTRATION_V3.json')['hbench_v3_ranked']
    treg = C.read(STEP5 / 'benchmark/tsbs/nested_run1_HARNESS_REGISTRATION.json')
    hb = C.read(REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json')['hbench_v3_ranked']
    for k in ('tsbs_natural', 'tsbs_aligned'):
        m3[k]['space_labels'] = [v['label'] for v in treg['variants'] if v['kind'] == 'cover']
        m3[k]['hbench_labels'] = [v['label'] for v in treg['variants'] if v['kind'] == 'cover' and v['v3_deployment_id'] in hb]
    comp = compare(perf3); wcsv('RF1_RF3_COMPARISON.csv', comp)
    rc, taus = rank_changes(perf3, m1, m3); wcsv('RANK_CHANGES.csv', rc)
    pres = preservation(m1, m3, taus)
    C.dump(HERE / 'PRESERVATION_METRICS.json', pres)
    C.dump(HERE / 'METHOD_METRICS_RF3.json', m3)
    pn = per_node_rows(); wcsv('STORAGE_PER_NODE.csv', pn)
    agg = aggregate_rows(si, st, ss, pn); wcsv('STORAGE_AGGREGATE.csv', agg)
    proj, disk = projection(agg, st); wcsv('RF3_SCALE_STORAGE_PROJECTION.csv', proj); capacity_md(proj, disk, agg)
    tel = telemetry_summary(); wcsv('TELEMETRY_SUMMARY.csv', tel)
    C.dump(HERE / 'ANALYSIS.json', {'created_utc': datetime.now(timezone.utc).isoformat(), 'bootstrap_resamples': A.B, 'seed': A.SEED,
                                    'comparison': 'cross-campaign, not paired; topology and replication confounded',
                                    'firewall': 'retrospective only; no feedback into activation/specs/plans/Stage 7-8/HBench'})
    print('ANALYSIS5', {k: (v['rf1']['measured_best'], v['rf3']['measured_best'], v['decision_stability']) for k, v in pres.items()})


if __name__ == '__main__':
    main()
