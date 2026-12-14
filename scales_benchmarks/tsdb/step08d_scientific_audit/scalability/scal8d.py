"""Step 8D Task C - revised scalability decomposition with explicit metric provenance (offline).

    python scal8d.py -> SCALABILITY_DECOMPOSITION_REVISED.csv

Each quantity sits in its own column with its own evidence class; nothing is substituted by zero and no logical factor is
labelled as a measurement:
  logical_cardinality_ratio      LOGICAL_DESIGN   calibration_config.json scales (devices / stations / hosts; metric cells / events)
  physical_storage_ratio_*       MEASURED_STEP6   du allocated bytes and live SSTable bytes, 3 replicas, after load / after ingestion
  query_population_ratio         QUERY_DEFINITION entities a query touches (IoT fixed d_0-d_8; TPCx all stations; TSBS roster flag)
  cql_request_ratio              MEASURED_STEP7   Python Session.execute calls per timed execution (raw records)
  rows_ratio                     MEASURED_STEP7   client-consumed rows (IoT iterated rows, TPCx result rows); TSBS: not recorded
  latency_ratio                  MEASURED_STEP7   decision metric (deployment level) or pooled class mean (template level)
Deployment-level and query-template-level records are separate (record_level).
"""
from __future__ import annotations

import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
S6, S7 = TS / 'step06_storage_calibration', TS / 'step07_performance'
CFG = json.loads((S6 / 'config/calibration_config.json').read_text())['scales']
SPAN = {'iot': ('S0', ['S1', 'S2', 'S3']), 'tpcx': ('S0', ['S1']), 'tsbs': ('S0', ['S1'])}
ENT = {'iot': 'devices', 'tpcx': 'stations', 'tsbs': 'hosts'}
CELLS = {'iot': 'metric_cells', 'tpcx': 'events', 'tsbs': 'metric_cells'}
METRIC = {'iot': 'decision_metric_uniform_class_mean_ms', 'tpcx': 'decision_metric_read_mean_ms', 'tsbs': 'natural_mix_mean_ms'}
CQL = {'iot': 'mean_cql_requests', 'tpcx': 'mean_cql_requests_per_read', 'tsbs': 'mean_cql_requests'}
STORAGE_ALIAS = {'BASELINE_Q8_OPTIMIZED': 'BASELINE_ORIGINAL'}   # same keyspace/table, different Q8 read plan only
ROWS = {'iot': 'mean_rows_iterated', 'tpcx': 'mean_rows_per_read', 'tsbs': None}
POP = {'iot': ('FIXED_DEVICE_SUBSET d_0-d_8', lambda lo, hi, roster: 1.0),
       'tpcx': ('ALL_STATIONS (2 read windows per station)', lambda lo, hi, roster: CFG['tpcx'][hi]['stations'] / CFG['tpcx'][lo]['stations']),
       'tsbs': (None, lambda lo, hi, roster: CFG['tsbs'][hi]['hosts'] / CFG['tsbs'][lo]['hosts'] if roster else 1.0)}


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def ratio(a, b):
    return a / b if a is not None and b not in (None, 0) else None


def base_row(b, level, lo, hi):
    return {'benchmark': b, 'record_level': level, 'from_scale': lo, 'to_scale': hi,
            'logical_cardinality_ratio_entities': CFG[b][hi][ENT[b]] / CFG[b][lo][ENT[b]],
            'logical_cardinality_ratio_cells_or_events': CFG[b][hi][CELLS[b]] / CFG[b][lo][CELLS[b]],
            'logical_cardinality_unit': f'{ENT[b]}; {CELLS[b]}', 'logical_cardinality_evidence': 'LOGICAL_DESIGN (calibration_config.json)'}


def main():
    agg = {(r['benchmark'], r['scale'], r['deployment']): r for r in rcsv(S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv')
           if r['phase'] in ('after_load', 'after_ingestion')}
    perf = {(r['benchmark'], r['scale'], r['variant']): r for r in rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv')}
    out = []
    # ------------------------------------------------------------- deployment level
    for b, (lo, his) in SPAN.items():
        deps = sorted({k[2] for k in perf if k[0] == b and not k[2].lower().endswith('_aa')})
        for hi in his:
            for d in deps:
                pl, ph = perf.get((b, lo, d)), perf.get((b, hi, d)); sd = STORAGE_ALIAS.get(d, d); sl, sh = agg.get((b, lo, sd)), agg.get((b, hi, sd))
                r = base_row(b, 'DEPLOYMENT', lo, hi); r.update({'deployment': d, 'query_template': 'ALL (decision metric)', 'cohort': 'natural' if b == 'tsbs' else ''})
                r['physical_storage_ratio_allocated'] = ratio(fnum(sh and sh['aggregate_allocated_bytes']), fnum(sl and sl['aggregate_allocated_bytes']))
                r['physical_storage_ratio_live_sstable'] = ratio(fnum(sh and sh['aggregate_live_sstable_bytes']), fnum(sl and sl['aggregate_live_sstable_bytes']))
                r['physical_storage_evidence'] = ('MEASURED_STEP6 (du allocated; live SSTable bytes; 3 replicas)' + (f'; same physical table as {sd}' if sd != d else '')) if r['physical_storage_ratio_allocated'] else ''
                pop_lab, pop_f = POP[b]
                r['query_population_type'] = pop_lab or 'MIXED (natural cohort: complete-roster and fixed-subset templates)'
                r['query_population_ratio'] = pop_f(lo, hi, None) if b != 'tsbs' else None
                r['query_population_evidence'] = 'QUERY_DEFINITION' if b != 'tsbs' else ''
                r['cql_request_ratio'] = ratio(fnum(ph and ph[CQL[b]]), fnum(pl and pl[CQL[b]])) if pl and ph else None
                r['cql_request_evidence'] = 'MEASURED_STEP7 (Python Session.execute calls per execution)' if r['cql_request_ratio'] else ''
                r['rows_ratio'] = ratio(fnum(ph[ROWS[b]]), fnum(pl[ROWS[b]])) if ROWS[b] and pl and ph else None
                r['rows_evidence'] = 'MEASURED_STEP7 (client-consumed rows)' if r['rows_ratio'] is not None else ''
                r['latency_ratio'] = ratio(fnum(ph and ph[METRIC[b]]), fnum(pl and pl[METRIC[b]])) if pl and ph else None
                r['latency_evidence'] = f'MEASURED_STEP7 ({METRIC[b]})' if r['latency_ratio'] else ''
                out.append(r)
    # ------------------------------------------------------------- query-template level (raw records, A/A replicas excluded)
    for b, (lo, his) in SPAN.items():
        acc = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0, None])     # n, latency, cql, rows, rows_n, roster
        for s in [lo] + his:
            with gzip.open(S7 / f'analysis/RAW_RECORDS_{b}_{s}.csv.gz', 'rt') as f:
                for x in csv.DictReader(f):
                    if x['reference_status'] == 'AA_CONTROL':
                        continue
                    a = acc[(s, x['cohort'], x['query_class'])]
                    a[0] += 1; a[1] += float(x['elapsed_ms']); a[2] += float(x['cql_requests'])
                    if x['returned_rows'] not in ('', None):
                        a[3] += float(x['returned_rows']); a[4] += 1
                    a[5] = x['complete_host_roster']
        for hi in his:
            for (s, coh, q), a in sorted(acc.items()):
                if s != lo or (hi, coh, q) not in acc:
                    continue
                h = acc[(hi, coh, q)]
                r = base_row(b, 'QUERY_TEMPLATE', lo, hi); r.update({'deployment': 'ALL_NON_AA_VARIANTS_POOLED', 'query_template': q, 'cohort': coh})
                r['physical_storage_ratio_allocated'] = None; r['physical_storage_ratio_live_sstable'] = None; r['physical_storage_evidence'] = ''
                roster = a[5] == 'True'
                pop_lab, pop_f = POP[b]
                r['query_population_type'] = pop_lab or ('COMPLETE_HOST_ROSTER' if roster else 'FIXED_HOST_SUBSET')
                r['query_population_ratio'] = pop_f(lo, hi, roster); r['query_population_evidence'] = 'QUERY_DEFINITION'
                r['cql_request_ratio'] = (h[2] / h[0]) / (a[2] / a[0]); r['cql_request_evidence'] = 'MEASURED_STEP7 (raw records, pooled)'
                r['rows_ratio'] = ((h[3] / h[4]) / (a[3] / a[4])) if a[4] and h[4] and a[3] else None
                r['rows_evidence'] = 'MEASURED_STEP7 (client-consumed rows, raw records)' if r['rows_ratio'] is not None else ''
                r['latency_ratio'] = (h[1] / h[0]) / (a[1] / a[0]); r['latency_evidence'] = 'MEASURED_STEP7 (pooled class mean, raw records)'
                out.append(r)
    for r in out:
        miss = []
        if r['physical_storage_ratio_allocated'] is None:
            miss.append('physical_storage: NOT_TEMPLATE_SPECIFIC (storage is a deployment property; see DEPLOYMENT records)'
                        if r['record_level'] == 'QUERY_TEMPLATE' else 'physical_storage: NOT_MEASURED')
        if r['query_population_ratio'] is None:
            miss.append('query_population: MIXED cohort (see QUERY_TEMPLATE records)')
        if r['rows_ratio'] is None:
            miss.append('rows: NOT_RECORDED by the TSBS harness' if r['benchmark'] == 'tsbs' else 'rows: NOT_AVAILABLE')
        if r['cql_request_ratio'] is None:
            miss.append('cql_requests: NOT_MEASURED')
        r['missing_value_reason'] = '; '.join(miss)
        r['source_artifacts'] = ('step06 analysis/STORAGE_AGGREGATE_SCALES.csv; step07 analysis/PERFORMANCE_BY_SCALE.csv' if r['record_level'] == 'DEPLOYMENT'
                                 else f"step07 analysis/RAW_RECORDS_{r['benchmark']}_*.csv.gz") + '; step06 config/calibration_config.json'
        for k, v in list(r.items()):
            if v is None:
                r[k] = 'NA'
    keys = list(out[0])
    with (HERE / 'SCALABILITY_DECOMPOSITION_REVISED.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(out)
    iot = [r for r in out if r['benchmark'] == 'iot' and r['record_level'] == 'DEPLOYMENT' and r['to_scale'] == 'S3']
    print('SCAL8D', len(out), 'rows; IoT S0->S3 allocated', [r['physical_storage_ratio_allocated'] for r in iot])


if __name__ == '__main__':
    main()
