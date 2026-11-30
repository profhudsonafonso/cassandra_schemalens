"""Normalized raw records (Step 7 schema, section 24) + TSBS fixed- vs full-roster growth. Reads completed runs only.

    python raw7.py   -> analysis/RAW_RECORDS_<bench>_<scale>.csv.gz, analysis/TSBS_ROSTER_GROWTH.csv
"""
import csv, glob, gzip, json, statistics as st
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent; STEP7 = HERE.parent; REPO = STEP7.parents[2]
reg = {'iot': json.loads((REPO / 'iot_benchmark/v3_unified/PREREGISTRATION_V3.json').read_text()),
       'tsbs': json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text()),
       'tpcx': json.loads((REPO / 'tpcx_iot/v3_unified/PREREGISTRATION_V3.json').read_text())}
hb_tsbs = {v['label'] for v in reg['tsbs']['variants'] if v['kind'] == 'cover' and v['v3_deployment_id'] in reg['tsbs']['hbench_v3_ranked']}
hb_tpcx = set(reg['tpcx']['hbench_v3_ranked']); hb_iot = {'R3H_38939db96444'}
def ref(b, v):
    if v.lower().endswith('_aa'): return 'AA_CONTROL'
    if v.startswith(('BASELINE', 'b_tpcx', 'B_tsbs')): return 'EXTERNAL_REFERENCE'
    return 'V3_VIABLE'
growth = defaultdict(dict)
for b, sub in (('iot', 'benchmark/iot/{s}'), ('tpcx', 'benchmark/tpcx/{s}'), ('tsbs', 'benchmark/tsbs/{s}-N')):
    for s in ('S0', 'S1', 'S2', 'S3'):
        d = STEP7 / sub.format(s=s); best = None
        for m in sorted(glob.glob(str(d / 'run*_RUN7.json'))):
            r = json.loads(Path(m).read_text())
            if r['status'] == 'COMPLETE': best = (Path(m).name.split('_')[0], r)
        if not best: continue
        name, r = best; run = d / name
        raw = run / ('raw_reads.csv' if b == 'tpcx' else 'raw_latencies.csv')
        roster = {}
        if b == 'tsbs':
            roster = {i['instance_key']: bool(i['params'].get('complete_host_roster')) for i in json.loads((d / f'{name}_BOUND_INSTANCES.json').read_text())}
        hb = {'iot': hb_iot, 'tpcx': hb_tpcx, 'tsbs': hb_tsbs}[b]
        with gzip.open(HERE / f'RAW_RECORDS_{b}_{s}.csv.gz', 'wt', newline='') as f:
            w = None
            for x in csv.DictReader(raw.open()):
                v = x['variant']
                rec = {'benchmark': b, 'scale': s, 'dataset_hash': '', 'deployment_id': v, 'hbench_membership': v.replace('_AA', '').replace('_aa', '') in hb and not v.lower().endswith('_aa'),
                       'reference_status': ref(b, v), 'cohort': ('natural' if x['query_id'].startswith('N') else 'aligned') if b == 'tsbs' else '',
                       'repetition': x['rep'], 'query_class': x.get('query_id', 'Q_READ_2_WINDOWS'), 'instance_id': x.get('instance_id', x.get('query_index')),
                       'elapsed_ms': x['latency_ms'], 'returned_rows': x.get('result_rows', x.get('iterated_rows', '')),
                       'cql_requests': x.get('cql_requests', x.get('execute_calls', '')), 'physical_writes': '', 'oracle_ok': x['oracle_ok'],
                       'error_status': 'OK', 'timeout_status': 'NONE', 'run_id': r['run_id'],
                       'complete_host_roster': roster.get(x.get('instance_id'), '') if b == 'tsbs' else ''}
                if w is None:
                    w = csv.DictWriter(f, fieldnames=list(rec)); w.writeheader()
                w.writerow(rec)
                if b == 'tsbs':
                    growth[(rec['cohort'], rec['query_class'], roster.get(x['instance_id']))].setdefault(s, []).append(float(x['latency_ms']))
rows = []
for (coh, q, full), d in sorted(growth.items(), key=lambda kv: (kv[0][0], kv[0][1])):
    if 'S0' in d and 'S1' in d:
        rows.append({'cohort': coh, 'query_class': q, 'complete_host_roster': full, 'S0_mean_ms_all_variants': st.mean(d['S0']), 'S1_mean_ms_all_variants': st.mean(d['S1']),
                     'ratio_S1_over_S0': st.mean(d['S1']) / st.mean(d['S0']), 'population_type': 'FULL_POPULATION (hosts x10)' if full else 'FIXED_HOST_SUBSET'})
with (HERE / 'TSBS_ROSTER_GROWTH.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('raw7', len(rows), 'tsbs classes')
