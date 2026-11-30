"""Step 8 explainability: physical design facts joined with measured behaviour, per benchmark/scale/deployment.

    python explain8.py  -> EXPLAINABILITY_JOIN.csv, EMPIRICAL_ASSOCIATIONS.csv, SCALABILITY_DECOMPOSITION.csv
Columns are labelled by evidence type: RECONSTRUCTED (Step 8A), MEASURED_STEP6 (storage), MEASURED_STEP7 (latency, fan-out,
ingestion). Associations are Spearman rank correlations across the deployments of one completed scenario: OBSERVED ASSOCIATION,
not causal evidence. Causal statements in the report are labelled as proposed explanations.
"""
import csv, json, math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent; S8 = HERE.parent; TS = S8.parent; S6 = TS / 'step06_storage_calibration'; S7 = TS / 'step07_performance'
REF = {'iot': 'BASELINE_ORIGINAL', 'tpcx': 'b_tpcx_logical_raw', 'tsbs': 'B_tsbs_series_bigint'}
METRIC = {'iot': 'decision_metric_uniform_class_mean_ms', 'tpcx': 'decision_metric_read_mean_ms', 'tsbs': 'natural_mix_mean_ms'}
FANOUT = {'iot': 'mean_cql_requests', 'tpcx': 'mean_cql_requests_per_read', 'tsbs': 'mean_cql_requests'}


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v); i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    if len(x) < 3:
        return None
    rx, ry = rank(x), rank(y); mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry)); den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None


def main():
    summ = {(r['benchmark'], r['scale'], r['deployment']): r for r in rcsv(S8 / 'partition_analysis/DEPLOYMENT_SCALE_SUMMARY.csv')}
    rows_t = rcsv(S8 / 'partition_analysis/PARTITION_ROW_STATISTICS.csv')
    agg = {(r['benchmark'], r['scale'], r['deployment']): float(r['aggregate_allocated_bytes']) for r in rcsv(S6 / 'analysis/STORAGE_AGGREGATE_SCALES.csv')
           if r['phase'] in ('after_load', 'after_ingestion')}
    perf = rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv'); join = []
    for p in perf:
        b, s, v = p['benchmark'], p['scale'], p['variant']; dep = v.replace('_AA', '').replace('_aa', '')
        if v.lower().endswith('_aa'):
            continue
        sm = summ.get((b, s, dep)); tabs = [r for r in rows_t if r['benchmark'] == b and r['scale'] == s and r['deployment'] == dep]
        widths = sorted({t for r in tabs for t in ('60s', '3600s', 'minute', 'hour', 'day') if t in r['table']})
        join.append({'benchmark': b, 'scale': s, 'deployment': v, 'tables': len(tabs), 'table_names': ';'.join(r['table'] for r in tabs),
                     'temporal_bucket_widths_in_names': ';'.join(widths) or 'none',
                     'partitions_total_RECONSTRUCTED': sm['distinct_partitions'] if sm else None,
                     'max_rows_per_partition_RECONSTRUCTED': sm['max_rows_in_a_partition'] if sm else None,
                     'storage_aggregate_bytes_MEASURED_STEP6': agg.get((b, s, dep)),
                     'storage_over_reference_MEASURED_STEP6': agg.get((b, s, dep)) / agg[(b, s, REF[b])] if agg.get((b, s, dep)) and agg.get((b, s, REF[b])) else None,
                     'cql_requests_per_query_MEASURED_STEP7': float(p[FANOUT[b]]) if p.get(FANOUT[b]) else None,
                     'latency_ms_MEASURED_STEP7': float(p[METRIC[b]]),
                     'aligned_latency_ms_MEASURED_STEP7': float(p['aligned_mix_mean_ms']) if b == 'tsbs' else None,
                     'ingest_events_per_s_MEASURED_STEP7': float(p['ingest_events_per_second_mean']) if b == 'tpcx' else None})
    wcsv('EXPLAINABILITY_JOIN.csv', join)
    assoc = []
    for (b, s) in sorted({(r['benchmark'], r['scale']) for r in join}):
        xs = [r for r in join if r['benchmark'] == b and r['scale'] == s and r['latency_ms_MEASURED_STEP7'] is not None]
        for lab, col in (('cql_requests_per_query', 'cql_requests_per_query_MEASURED_STEP7'), ('storage_aggregate_bytes', 'storage_aggregate_bytes_MEASURED_STEP6'),
                         ('partitions_total', 'partitions_total_RECONSTRUCTED'), ('max_rows_per_partition', 'max_rows_per_partition_RECONSTRUCTED')):
            pts = [(float(r[col]), r['latency_ms_MEASURED_STEP7']) for r in xs if r[col] not in (None, '')]
            assoc.append({'benchmark': b, 'scale': s, 'factor': lab, 'n_deployments': len(pts), 'spearman_vs_latency': spearman([a for a, _ in pts], [c for _, c in pts]),
                          'label': 'OBSERVED ASSOCIATION (not causal)'})
        if b == 'tpcx':
            pts = [(float(r['storage_aggregate_bytes_MEASURED_STEP6']), r['ingest_events_per_s_MEASURED_STEP7']) for r in xs if r['storage_aggregate_bytes_MEASURED_STEP6']]
            assoc.append({'benchmark': b, 'scale': s, 'factor': 'storage_aggregate_bytes vs ingest_events_per_s', 'n_deployments': len(pts),
                          'spearman_vs_latency': spearman([a for a, _ in pts], [c for _, c in pts]), 'label': 'OBSERVED ASSOCIATION (not causal)'})
    wcsv('EMPIRICAL_ASSOCIATIONS.csv', assoc)
    # database-size scalability vs query-work scalability (S0 control -> largest completed scale)
    dec = []
    growth = rcsv(S7 / 'analysis/TSBS_ROSTER_GROWTH.csv')
    for b, s_hi in (('iot', 'S3'), ('tpcx', 'S1'), ('tsbs', 'S1')):
        for v in sorted({r['deployment'] for r in join if r['benchmark'] == b}):
            lo = next((r for r in join if r['benchmark'] == b and r['scale'] == 'S0' and r['deployment'] == v), None)
            hi = next((r for r in join if r['benchmark'] == b and r['scale'] == s_hi and r['deployment'] == v), None)
            if lo and hi and lo['storage_aggregate_bytes_MEASURED_STEP6']:
                dec.append({'benchmark': b, 'deployment': v, 'from': 'S0', 'to': s_hi,
                            'database_size_ratio_MEASURED_STEP6': hi['storage_aggregate_bytes_MEASURED_STEP6'] / lo['storage_aggregate_bytes_MEASURED_STEP6'],
                            'query_work_ratio_cql_requests_MEASURED_STEP7': (hi['cql_requests_per_query_MEASURED_STEP7'] or 0) / lo['cql_requests_per_query_MEASURED_STEP7'] if lo['cql_requests_per_query_MEASURED_STEP7'] else None,
                            'latency_ratio_MEASURED_STEP7': hi['latency_ms_MEASURED_STEP7'] / lo['latency_ms_MEASURED_STEP7']})
    for g in growth:
        dec.append({'benchmark': 'tsbs', 'deployment': f"ALL VARIANTS / {g['cohort']} {g['query_class']}", 'from': 'S0', 'to': 'S1',
                    'database_size_ratio_MEASURED_STEP6': 10.0, 'query_work_ratio_cql_requests_MEASURED_STEP7': 'x10 hosts' if g['complete_host_roster'] == 'True' else 'fixed',
                    'latency_ratio_MEASURED_STEP7': float(g['ratio_S1_over_S0']), 'population_type': g['population_type']})
    wcsv('SCALABILITY_DECOMPOSITION.csv', dec)
    print('EXPLAIN8', len(join), 'rows;', [(a['benchmark'], a['scale'], a['factor'], None if a['spearman_vs_latency'] is None else round(a['spearman_vs_latency'], 2)) for a in assoc])


if __name__ == '__main__':
    main()
